"""GoldenNugget Mobile helper — sideload the mobile app and deliver its pairing file.

GoldenNugget Mobile (github.com/GoldensHQ/GoldenNugget-mobile) is the
on-device port of this app. It is a sideloaded IPA whose minimuxer core needs a
pairing record to talk to the phone it runs on. The device is already paired
with this desktop app over usbmuxd, so GoldenNugget is the right host to
produce that record and hand it to the mobile app:

* the **RemotePairing** record (``identifier``, ``private_key``,
  ``public_key``) is the one the app needs on iOS 26.4+; it is produced by
  pair-setup on the lockdown link and needs no Wi-Fi pairing and no PIN;
* the older **lockdown** record is whatever the lockdown client holds
  (``ld.pair_record``) — the same shape ``jitterbugpair`` writes — and is a
  fallback for older systems;
* both are dumped as an **XML plist** (the mobile app's importer only accepts
  UTF-8 text plists, never binary);
* delivery rides ``com.apple.mobile.house_arrest`` (AFC onto one app's
  container): the app reads ``Documents/pairingfile.mobiledevicepairing``
  at launch, so the file must land exactly there, with that exact name;
* installing the IPA goes through InstallationProxy (the same channel Xcode
  deploys with). The IPA must already be signed — unsigned/sideloaded-store
  bundles fail here the same way they fail anywhere else, and an unsigned
  install on a modern iOS needs Developer Mode enabled on the device;

All entry points are async and only ever talk through ``lockdown_session``.
"""
from __future__ import annotations

import asyncio
import logging
import os
import plistlib
import shutil
import sys
from pathlib import Path

# Host pair-record storage locations used by libimobiledevice (simpleidevice).
# The record is a plist named ``<udid>.plist`` in one of these folders; we
# probe each in turn, since a record may have been stored by macOS/iTunes,
# by the usbmuxd daemon, or by a previous GoldenNugget run.
_HOST_PAIR_RECORD_DIRS = (
    ("/var/db/lockdown",),                       # macOS
    ("/var/lib/lockdown",),                      # Linux
)


def _host_pair_record_paths(udid: str) -> list[Path]:
    """Candidate on-disk locations of the host pair record for ``udid``."""
    paths: list[Path] = []
    if sys.platform == "win32":
        import os
        base = os.environ.get("PROGRAMDATA") or os.environ.get("ALLUSERSPROFILE")
        if base:
            paths.append(Path(base) / "Apple" / "Lockdown" / f"{udid}.plist")
    else:
        for (base,) in _HOST_PAIR_RECORD_DIRS:
            paths.append(Path(base) / f"{udid}.plist")
    # pymobiledevice3's own cache folder (home directory).
    paths.append(Path.home() / f"{udid}.plist")
    return paths


def _read_host_pair_record(udid: str) -> dict:
    """Read the host's stored pair record for ``udid`` from disk.

    simpleidevice does not expose the pair record through its lockdown
    adapter, so we read the same plist libimobiledevice writes. Returns an
    empty dict when no record is available.
    """
    for path in _host_pair_record_paths(udid):
        try:
            with path.open("rb") as f:
                data = plistlib.load(f)
        except (FileNotFoundError, PermissionError, OSError,
                plistlib.InvalidFileException, ValueError):
            continue
        if isinstance(data, dict) and data:
            log.debug("loaded host pair record from %s", path)
            return data
    return {}


from simpleidevice.exceptions import AppNotInstalledError
from simpleidevice.services.house_arrest import HouseArrestService
from simpleidevice.services.installation_proxy import InstallationProxyService
from simpleidevice.apple_id import Anisette, AppleID
from simpleidevice.developer import Developer

from src.devicemanagement.session import lockdown_session
from typing import Any
from src.exceptions.nugget_exception import NuggetException

log = logging.getLogger("GoldenNugget.mobile_helper")

MOBILE_APP_BUNDLE_ID = "com.awesomenull.goldennugget"
MOBILE_APP_NAME = "GoldenNugget Mobile"
PAIRING_FILE_NAME = "pairingfile.mobiledevicepairing"

# The keys GoldenNugget Mobile's lockdown parser requires before it will hand a
# record to minimuxer (``Vendor/MinimuxerCommon/PairingFile.swift``:
# ``LockdownPairingFile.missingKeys``). The host's stored record is keyed by its
# FILE NAME, so it carries no ``UDID`` at all — exporting it untouched produced
# a file the app rejected ("Missing keys: UDID") on every device.
PAIRING_RECORD_KEYS = (
    "DeviceCertificate",
    "EscrowBag",
    "HostCertificate",
    "HostID",
    "HostPrivateKey",
    "RootCertificate",
    "RootPrivateKey",
    "SystemBUID",
    "UDID",
    "WiFiMACAddress",
)

# An iOS 17+ RemotePairing record has none of the lockdown keys and needs no
# completion; the app parses it by its own shape.
REMOTE_PAIRING_KEYS = ("identifier", "private_key", "public_key")
REMOTE_PAIRING_TIMEOUT = 180.0
LATEST_RELEASE_API = (
    "https://api.github.com/repos/GoldensHQ/GoldenNugget-mobile/releases/latest"
)
ZSIGN_NAME = "zsign"
ZSIGN_BUILD_HINT = (
    "cd src/simpleidevice && make -C 3rd_party/zsign/build/linux"
)

def _zsign_relative_candidates() -> tuple[Path, ...]:
    binary = Path("zsign.exe" if sys.platform == "win32" else "zsign")
    base = getattr(sys, "_MEIPASS", None)
    candidates: list[Path] = []
    if base:
        candidates.append(Path(base) / binary)
        candidates.append(Path(base) / "tools" / binary)
        candidates.append(Path(base) / "idevice" / binary)
    repo_root = Path(__file__).resolve().parents[2]
    candidates.append(repo_root / "src" / "simpleidevice" / "build" / "tools" / binary)
    candidates.append(repo_root / "src" / "simpleidevice" / "tools" / binary)
    candidates.append(repo_root / "src" / "simpleidevice" / "3rd_party" / "zsign" / "bin" / binary)
    candidates.append(repo_root / "idevice" / binary)
    # Sibling checkout of simpleidevice (dev environment).
    sibling = repo_root.parent / "simpleidevice"
    candidates.append(sibling / "build" / "tools" / binary)
    candidates.append(sibling / "3rd_party" / "zsign" / "bin" / binary)
    return tuple(candidates)


def find_zsign(override: str | None = None) -> str | None:
    """Resolve the ``zsign`` binary shipped with simpleidevice, or ``None``."""
    candidates = [override, shutil.which("zsign"), *(str(p) for p in _zsign_relative_candidates())]
    for candidate in candidates:
        if candidate and os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
    return None


async def sign_ipa(
    input_path: str,
    output_path: str,
    *,
    cert_file: str | None = None,
    pkey_file: str | None = None,
    prov_file: str | None = None,
    password: str | None = None,
    adhoc: bool = False,
    bundle_id: str | None = None,
    bundle_version: str | None = None,
    display_name: str | None = None,
    entitlements_file: str | None = None,
) -> str:
    """Sign an IPA with zsign and return the output path.

    Uses the zsign binary resolved by :func:`find_zsign`. Raises
    :class:`NuggetException` on failure.
    """
    zsign = find_zsign()
    if not zsign:
        raise NuggetException(
            "The zsign signer was not found. Build simpleidevice (zsign) first.")
    args: list[str] = []
    if cert_file:
        args += ["-c", cert_file]
    if pkey_file:
        args += ["-k", pkey_file]
    if prov_file:
        args += ["-m", prov_file]
    if password:
        args += ["-p", password]
    if adhoc:
        args.append("-a")
    if bundle_id:
        args += ["-b", bundle_id]
    if bundle_version:
        args += ["-r", bundle_version]
    if display_name:
        args += ["-n", display_name]
    if entitlements_file:
        args += ["-e", entitlements_file]
    args += ["-o", output_path, input_path]
    proc = await asyncio.create_subprocess_exec(
        zsign, *args, stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT)
    stdout, _ = await proc.communicate()
    if proc.returncode != 0:
        raise NuggetException(
            "zsign failed: " + (stdout.decode("utf-8", "replace").strip() or "no output"))
    log.info("signed %s -> %s", input_path, output_path)
    return output_path


def _normalize_app_id_name(name: str) -> str:
    """Mirror isideload's ``normalize_app_names``: ASCII alphanumeric only."""
    result = "".join(c for c in (name or "") if c.isascii() and c.isalnum())
    return result or "App"


def _device_display_name(udid: str) -> str:
    """Best-effort device name from lockdown; falls back to ``iPhone``."""
    try:
        import asyncio
        import concurrent.futures

        async def _read() -> str:
            async with lockdown_session(udid) as ld:
                value = await ld.get_value(key="DeviceName")
                return str(value).strip() if value else ""

        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
                    return ex.submit(asyncio.run, _read()).result(timeout=10) or "iPhone"
            return asyncio.run(_read()) or "iPhone"
        except RuntimeError:
            return asyncio.run(_read()) or "iPhone"
    except Exception:
        return "iPhone"


def sign_ipa_with_apple_id(
    input_path: str,
    apple_id: str,
    password: str,
    udid: str,
    bundle_id: str = "com.awesomenull.goldennugget",
    two_factor: Any = None,
    machine_name: str = "GoldenNugget",
    team_id: str | None = None,
) -> str:
    """Sign an IPA using a free Apple ID developer account.

    Performs GrandSlam sign-in, creates/reuses a development certificate,
    ensures an App ID, downloads a provisioning profile and then signs with
    zsign.  ``two_factor`` is an optional callable receiving a
    ``TwoFactorRequest`` and returning the answer string (or ``None`` to
    abort).
    """
    import asyncio
    import os
    import tempfile

    anisette = Anisette()
    account = AppleID(apple_id, anisette, two_factor=two_factor)
    try:
        account.login(password)
        developer = Developer(apple_id=account)
        try:
            teams = developer.list_teams() or []
            if not teams:
                raise NuggetException("No developer teams available for this Apple ID.")
            if team_id is None:
                team_id = teams[0].get("teamId") or teams[0].get("teamID")
            if not team_id:
                raise NuggetException("Could not determine the developer team id.")
            device_name = _device_display_name(udid)
            developer.register_device(team_id, udid, device_name, "ios")
            cert_pem, key_pem = developer.create_certificate(team_id, machine_name)
            app_id_id = developer.ensure_app_id(
                team_id, bundle_id, _normalize_app_id_name("GoldenNugget"))
            profile = developer.download_profile(team_id, app_id_id)
            log.info("downloaded profile: %d bytes", len(profile))

            tmp = tempfile.mkdtemp(prefix="gn_appleid_")
            try:
                cert_path = os.path.join(tmp, "cert.pem")
                key_path = os.path.join(tmp, "key.pem")
                profile_path = os.path.join(tmp, "profile.mobileprovision")
                with open(cert_path, "w", encoding="utf-8") as f:
                    f.write(cert_pem)
                with open(key_path, "w", encoding="utf-8") as f:
                    f.write(key_pem)
                with open(profile_path, "wb") as f:
                    f.write(profile)

                base, ext = os.path.splitext(input_path)
                output_path = base + "_appleid_signed" + (ext or ".ipa")
                asyncio.run(
                    sign_ipa(
                        input_path,
                        output_path,
                        cert_file=cert_path,
                        pkey_file=key_path,
                        prov_file=profile_path,
                        bundle_id=bundle_id,
                    )
                )
                return output_path
            finally:
                shutil.rmtree(tmp, ignore_errors=True)
        finally:
            developer.close()
    finally:
        account.close()
        anisette.close()


def is_remote_pairing_record(record: dict) -> bool:
    """Whether ``record`` is an iOS 17+ RemotePairing record, not a lockdown one."""
    return all(key in record for key in REMOTE_PAIRING_KEYS)


def missing_pairing_keys(record: dict) -> list[str]:
    """The lockdown keys GoldenNugget Mobile needs that ``record`` lacks.

    Empty for a RemotePairing record: it is a different format with its own
    key list and is exported as-is.
    """
    if is_remote_pairing_record(record):
        return []
    return [key for key in PAIRING_RECORD_KEYS if not record.get(key)]


def complete_pairing_record(record: dict, udid: str, *,
                            wifi_mac: str | None = None) -> dict:
    """Complete a host pair record with the values only the device knows.

    The host's stored record (usbmuxd / ``~/Library/Lockdown/<udid>.plist``)
    names the device by its **file name**, so ``UDID`` is never one of its
    keys, and records written by older hosts omit ``WiFiMACAddress`` too.
    GoldenNugget Mobile's lockdown parser requires both, so an untouched
    record is refused before minimuxer ever sees it.

    Existing values are never overwritten — the record is the device's own
    answer, and a stale WiFi MAC is not improved by guessing.
    """
    if not isinstance(record, dict) or not record:
        return {}
    if is_remote_pairing_record(record):
        return dict(record)
    completed = dict(record)
    if not completed.get("UDID") and udid:
        completed["UDID"] = str(udid)
    if not completed.get("WiFiMACAddress") and wifi_mac:
        completed["WiFiMACAddress"] = str(wifi_mac)
    return completed


def pairing_file_action(existing: bytes | None) -> str:
    """Whether the record already on the phone is kept or replaced.

    GoldenNugget Mobile can pair **itself** over RemotePairing (iOS 17+): its
    setup guide writes an ``.rppairing`` record (``identifier``,
    ``private_key``, ``public_key``) to the same path, and that record rides a
    transport a lockdown record cannot provide. Delivering ours on top of it
    forced the lockdown path, which some iOS 26.4+ setups cannot serve
    (``InvalidVPN``) — the app then started unpaired. So an app-generated
    record is kept; anything else (no file, an old lockdown record, a damaged
    file) is ours to replace.
    """
    if not existing:
        return "replace"
    try:
        parsed = plistlib.loads(existing)
    except Exception:
        return "replace"
    if isinstance(parsed, dict) and is_remote_pairing_record(parsed):
        return "keep"
    return "replace"


async def _lockdown_values(ld, keys: tuple[str, ...]) -> dict:
    """Best-effort ``GetValue`` lookups; a key the device refuses is skipped."""
    found: dict = {}
    for key in keys:
        try:
            value = await ld.get_value(key=key)
        except Exception as exc:                       # noqa: BLE001 - best effort
            log.debug("lockdown lookup of %s failed: %s", key, exc)
            continue
        if isinstance(value, str) and value.strip():
            found[key] = value.strip()
    return found


async def read_pairing_record(udid: str) -> dict:
    """The device's current pair record, completed for the mobile app.

    Uses the record the host already holds — no re-pair, so previously
    delivered records stay valid — and fills the two keys it cannot carry
    (``UDID``, and ``WiFiMACAddress`` when absent) from the live device.
    Raises :class:`NuggetException` when the device never confirmed trust.
    """
    async with lockdown_session(udid) as ld:
        record = _read_host_pair_record(udid)
        serial = udid
        values: dict = {}
        if record:
            # Only ask for what the record cannot answer on its own.
            wanted = ["UniqueDeviceID"]
            if not record.get("WiFiMACAddress"):
                wanted.extend(("WiFiMACAddress", "WiFiAddress"))
            values = await _lockdown_values(ld, tuple(wanted))
        else:
            # No host record on disk: still try to read what the device offers,
            # so a partially populated record can be completed and reported.
            values = await _lockdown_values(ld, ("UniqueDeviceID", "WiFiMACAddress", "WiFiAddress"))
            if values:
                record = {}
    wifi_mac = values.get("WiFiMACAddress") or values.get("WiFiAddress")
    return complete_pairing_record(
        record, values.get("UniqueDeviceID") or serial,
        wifi_mac=wifi_mac)


def pairing_record_xml(record: dict) -> bytes:
    """The pair record as an XML plist (UTF-8 text — the mobile app's only input)."""
    if not isinstance(record, dict) or not record:
        raise NuggetException(
            "The device did not return a pairing record. Re-pair the device "
            "(tap Trust on the phone) and try again.")
    missing = missing_pairing_keys(record)
    if "UDID" in missing:
        # Without a UDID the app cannot even name the record; refuse to write a
        # file it is guaranteed to reject instead of failing on the phone.
        raise NuggetException(
            "The pairing record has no UDID. GoldenNugget Mobile cannot use a "
            "lockdown record without it — reconnect and unlock the device, "
            "then export the pairing file again.")
    if missing:
        log.warning("pairing record is missing %s — GoldenNugget Mobile may "
                    "refuse it (a missing EscrowBag breaks backup-driven "
                    "operations)", ", ".join(missing))
    return plistlib.dumps(dict(record), fmt=plistlib.FMT_XML)


async def export_pairing_file(udid: str, dest: str) -> bytes:
    """Dump the device's current pair record to ``dest`` and return its bytes."""
    xml = pairing_record_xml(await read_pairing_record(udid))
    data = Path(dest)
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_bytes(xml)
    log.info("pairing record exported to %s", dest)
    return xml


# ---------------------------------------------------------------------------
# RemotePairing export (iOS 17+; required on iOS 26.4+)
#
# The lockdown record above only serves the lockdown transport, which some
# iOS 26.4+ setups cannot provide (``InvalidVPN`` on a userspace utun VPN).
# GoldenNugget Mobile's working transport is RemotePairing: its own setup guide
# pairs the phone with itself and stores an ``.rppairing`` record. The desktop
# produces the same kind of record with no Wi-Fi pairing, no PIN and no
# Settings → Developer → Paired Macs step: ``remotepairingdeviced`` is reachable
# through the lockdown link the helper already has
# (``com.apple.dt.remotepairingdeviced.lockdown``), and pair-setup on that
# already-trusted transport is promptless. That is the flow iLoader/AltStore
# use; pymobiledevice3 exposes it as ``RemotePairingLockdownService``.


def mobile_remote_pairing_xml(record: dict, identifier: str) -> bytes:
    """The rppairing record as GoldenNugget Mobile's XML plist.

    The service caches a record with the Ed25519 key pair and the remote-unlock
    key, but not the host identifier: pymobiledevice3's own pair record omits
    it because it re-derives the same UUIDv3-from-hostname on every run. The
    device stores that identifier as the host's ``accountID``, so the file
    handed to the phone has to carry it explicitly — GoldenNugget Mobile's
    ``RPPairingFile`` and the Rust ``RpPairingFile`` require all three keys.

    ``alt_irk`` is not included: it is the *device's* mDNS identity key, only
    used to authenticate Bonjour discovery. The phone reaches the device over
    the tunnel, where pair-verify uses the key pair alone.
    """
    private_key = record.get("private_key")
    public_key = record.get("public_key")
    if not isinstance(private_key, (bytes, bytearray)) or len(private_key) != 32:
        raise NuggetException(
            "The RemotePairing record has no 32-byte Ed25519 private key. "
            "Pair the device again.")
    if not isinstance(public_key, (bytes, bytearray)) or len(public_key) != 32:
        raise NuggetException(
            "The RemotePairing record has no 32-byte Ed25519 public key. "
            "Pair the device again.")
    if not isinstance(identifier, str) or not identifier.strip():
        raise NuggetException(
            "The RemotePairing record has no host identifier. Pair the device "
            "again.")
    return plistlib.dumps({
        "identifier": identifier.strip(),
        "private_key": bytes(private_key),
        "public_key": bytes(public_key),
    }, fmt=plistlib.FMT_XML)


async def export_remote_pairing_file(
    dest: str,
    *,
    udid: str,
    connection_type: str | None = None,
    timeout: float = REMOTE_PAIRING_TIMEOUT,
) -> dict:
    """RemotePairing export is not available on the simpleidevice backend.

    The native backend has no RemotePairing transport, so this raises
    :class:`NotImplementedError`. Use :func:`export_pairing_file` (lockdown
    record) instead.
    """
    raise NotImplementedError(
        "simpleidevice: RemotePairing export is not implemented "
        "(the native backend has no RemotePairing transport); use the "
        "lockdown pairing record instead.")


async def is_mobile_app_installed(udid: str, bundle_id: str = MOBILE_APP_BUNDLE_ID) -> dict | None:
    """Info about the installed mobile app on the device, or ``None``.

    The bundle id is matched by PREFIX: our in-repo engine signs the app with
    free provisioning, which renames ``com.awesomenull.goldennugget`` to
    ``com.awesomenull.goldennugget.<TEAM_ID>`` (an exact-equality lookup
    returned None and the helper kept claiming the app was not installed).
    """
    apps = await _installed_apps(udid)
    info, actual_id = _match_mobile_app(apps, bundle_id)
    if not info:
        return None
    return {
        "bundle_id": actual_id,
        "display_name": (info or {}).get("CFBundleDisplayName") or (info or {}).get("CFBundleName") or bundle_id,
        "version": (info or {}).get("CFBundleVersion", ""),
    }


async def _installed_apps(udid: str) -> dict:
    async with lockdown_session(udid) as ld:
        async with InstallationProxyService(lockdown=ld) as ip:
            return (await ip.get_apps(application_type="Any", calculate_sizes=False)) or {}


def _match_mobile_app(apps: dict, bundle_id: str = MOBILE_APP_BUNDLE_ID) -> tuple[dict | None, str | None]:
    """(info, actual bundle id) for GoldenNugget Mobile in ``apps`` or (None, None)."""
    for key in apps:
        if key == bundle_id or key.startswith(bundle_id + "."):
            return apps[key], key
    return None, None


async def install_ipa(udid: str, ipa_path: str, progress=None) -> None:
    """Install a signed ``.ipa`` on the device via InstallationProxy.

    :param progress: optional callback receiving the device-reported install
        percentage (0.0-100.0).
    """
    path = Path(ipa_path)
    if not path.is_file() or path.suffix.lower() != ".ipa":
        raise NuggetException(f"{path.name} is not an .ipa package.")
    if not path.stat().st_size:
        raise NuggetException(f"{path.name} is empty — the download did not finish.")

    def handler(percent_complete, *_args):
        if progress is not None:
            progress(float(percent_complete or 0.0))

    log.info("installing %s onto %s", path, udid)
    async with lockdown_session(udid) as ld:
        async with InstallationProxyService(lockdown=ld) as ip:
            await ip.install_from_local(path, handler=handler)
    log.info("install finished: %s", path.name)


async def send_pairing_to_app(udid: str, xml: bytes,
                              bundle_id: str | None = None,
                              app_name: str = MOBILE_APP_NAME) -> str:
    """Write a pairing record to ``Documents/pairingfile.mobiledevicepairing``.

    The record rides house_arrest (AFC into one app's container). The file must
    land exactly at ``Documents/pairingfile.mobiledevicepairing`` — the spot
    the mobile app's minimuxer reads at launch.

    A record the app generated **itself** is never replaced (see
    :func:`pairing_file_action`): on iOS 17+ its setup guide writes a
    RemotePairing record to the same path, and that record uses a transport
    the app cannot get from a lockdown record — overwriting it cost the user a
    working install (``InvalidVPN`` on iOS 26.4+). Returns ``"delivered"`` or
    ``"kept"`` for the caller to report.

    Two device quirks drive the shape of this function:

    * the engine's free provisioning appends ``.<TEAM_ID>`` to the bundle id at
      signing time, so ``bundle_id`` defaults to a prefix lookup over the
      installed apps;
    * ``VendDocuments`` on this app serves an AFC root every operation fails
      on (READ_DIR / FILE_OPEN status 10), seen even when ``Documents``
      exists — so the WHOLE container is vended (``VendContainer``) and the
      file is delivered under its ``Documents/`` prefix instead.
    """
    if bundle_id is None:
        installed = await is_mobile_app_installed(udid)
        if not installed:
            raise NuggetException(
                f"{app_name} is not installed on the device. Install the app "
                "first, then try again.")
        bundle_id = installed["bundle_id"]
    status = "delivered"
    async with lockdown_session(udid) as ld:
        house = HouseArrestService(lockdown=ld, documents_only=False)
        try:
            await house.send_command(bundle_id, "VendContainer")
            listing = await house.listdir(".")
            if "Documents" not in listing:
                await house.mkdir("Documents")
            existing = None
            try:
                existing = await house.get_file_contents(
                    f"Documents/{PAIRING_FILE_NAME}")
            except Exception:                       # no record yet, or unreadable
                existing = None
            if pairing_file_action(existing) == "keep":
                status = "kept"
                log.info("kept the app's own RemotePairing record in %s — a "
                         "lockdown record cannot serve that transport",
                         bundle_id)
            else:
                await house.set_file_contents(
                    f"Documents/{PAIRING_FILE_NAME}", xml)
        except AppNotInstalledError as e:
            raise NuggetException(
                f"{app_name} is not installed on the device. Install the app "
                "first, then send the pairing file again.") from e
        finally:
            try:
                await house.close()
            except Exception:
                pass
    if status == "delivered":
        log.info("pairing record delivered to %s/Documents/%s", bundle_id,
                 PAIRING_FILE_NAME)
    return status
