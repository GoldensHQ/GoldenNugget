"""GoldenNugget Mobile helper — sideload the mobile app and deliver its pairing file.

GoldenNugget Mobile (github.com/GoldensHQ/GoldenNugget-mobile) is the
on-device port of this app. It is a sideloaded IPA whose minimuxer core needs a
pairing record to talk to the phone it runs on. The device is already paired
with this desktop app over usbmuxd, so GoldenNugget is the right host to
produce that record and hand it to the mobile app:

* the **RemotePairing** record is what the desktop delivers (``Send Pairing
  File``): pair-verify/setup over the lockdown
  ``com.apple.dt.remotepairingdeviced.lockdown`` channel via simpleidevice
  (``sid_rp_pair_lockdown``), promptless because lockdownd only lends that
  service to an already-paired host. A classic lockdown record is *not*
  delivered by that button any more — GoldenNugget Mobile on iOS 17+ rejects
  it outright ("needs a Remote Pairing record"), so handing one over only
  looked like success (issue #109). The lockdown export stays for older
  systems only, it just has no button;
* an app-generated **RemotePairing** record (iOS 17+) is never overwritten:
  the phone pairs itself over a transport a desktop lockdown record cannot
  provide, so delivery keeps it;
* the record is dumped as an **XML plist** (the mobile app's importer only
  accepts UTF-8 text plists, never binary);
* delivery rides ``com.apple.mobile.house_arrest`` (AFC onto one app's
  container): the app reads ``Documents/pairingfile.mobiledevicepairing``
  at launch, so the file must land exactly there, with that exact name;
* installing the IPA goes through InstallationProxy (the same channel Xcode
  deploys with). The IPA must already be signed — unsigned/sideloaded-store
  bundles fail here the same way they fail anywhere else, and an unsigned
  install on a modern iOS needs Developer Mode enabled on the device;

All entry points are async and only ever talk through ``lockdown_session``.
"""
import asyncio
import logging
import os
import platform
import plistlib
import shutil
import sys
from pathlib import Path

def _read_host_pair_record(udid: str) -> dict:
    """Read the host's stored pair record for ``udid`` via simpleidevice.

    Returns an empty dict when no record is available.
    """
    from simpleidevice.pairing import load_host_pair_record

    record = load_host_pair_record(udid)
    if record:
        log.debug("loaded host pair record for %s", udid)
    return record


from typing import Any

from simpleidevice.apple_id import Anisette, AppleID
from simpleidevice.developer import Developer
from simpleidevice.exceptions import AppNotInstalledError
from simpleidevice.services.house_arrest import HouseArrestService
from simpleidevice.services.installation_proxy import InstallationProxyService

from src.devicemanagement.session import lockdown_session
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

def _zsign_relative_candidates() -> tuple[Path, ...]:
    binary = Path("zsign.exe" if sys.platform == "win32" else "zsign")
    base = getattr(sys, "_MEIPASS", None)
    if not base:
        return ()
    return (Path(base) / binary, Path(base) / "tools" / binary)


def find_zsign(override: str | None = None) -> str | None:
    """Resolve ``zsign`` from an override, PATH, or a bundled copy."""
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
            "The zsign signer was not found. Install zsign or set its path.")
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
        except Exception as exc:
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
    """Dump the device's current pair record to ``dest`` and return its bytes.

    The classic lockdown record. Kept for older systems/other callers; the
    Send Pairing File button no longer uses it (see
    :func:`export_remote_pairing_file`).
    """
    xml = pairing_record_xml(await read_pairing_record(udid))
    data = Path(dest)
    data.parent.mkdir(parents=True, exist_ok=True)
    data.write_bytes(xml)
    log.info("pairing record exported to %s", dest)
    return xml


def mobile_remote_pairing_xml(record: dict) -> bytes:
    """The mobile app's three RemotePairing keys as an XML plist.

    ``alt_irk`` (when the engine stored one) is deliberately left out of the
    delivered file: it is the device's mDNS identity key, only needed for
    Bonjour discovery, and the phone reaches the device where pair-verify
    uses the key pair alone. It stays in the desktop cache file.
    """
    if not isinstance(record, dict) or not is_remote_pairing_record(record):
        raise NuggetException(
            "The device did not return a Remote Pairing record. "
            "GoldenNugget Mobile on iOS 17+ cannot use a classic lockdown "
            "record — reconnect and unlock the device, then try again.")
    return plistlib.dumps(
        {key: record[key] for key in REMOTE_PAIRING_KEYS}, fmt=plistlib.FMT_XML)


async def export_remote_pairing_file(
    udid: str,
    dest: str,
    *,
    hostname: str | None = None,
    timeout: float = REMOTE_PAIRING_TIMEOUT,
) -> dict:
    """Pair the device over its lockdown link and write an rppairing record.

    ``dest`` is the desktop cache: a pairing file left there by an earlier
    run is reused (so repeat exports pair-verify instead of re-pairing as a
    new host), otherwise a fresh one is generated for ``hostname``. The
    returned ``xml`` is the mobile-compatible three-key record.

    Host-initiated and promptless: pair-setup runs on
    ``com.apple.dt.remotepairingdeviced.lockdown``, i.e. over the lockdown
    link that is already trusted, so there is no Trust dialog, no PIN and no
    Wi-Fi pairing. Raises :class:`NuggetException` when the engine has no
    lockdown RemotePairing entry point (a simpleidevice build older than the
    one that added ``sid_rp_pair_lockdown``) — callers must not fall back to
    delivering a lockdown record, which the mobile app rejects.

    Returns a dict with ``path``, ``xml``, ``name``, ``model`` and ``udid``.
    """
    from simpleidevice.pairing import RemotePairingPairing

    host = hostname or platform.node() or "GoldenNugget"
    target = Path(dest)
    target.parent.mkdir(parents=True, exist_ok=True)
    pairing = None
    if target.is_file():
        try:
            pairing = RemotePairingPairing.read(str(target))
        except Exception as exc:            # stale/corrupt cache: start fresh
            log.warning("cached RemotePairing record %s unreadable (%s); "
                        "generating a new one", target, exc)
    if pairing is None:
        pairing = RemotePairingPairing.generate(host)
    try:
        async with lockdown_session(udid) as ld:
            native = getattr(ld, "native_device", None)
            pair_lockdown = getattr(native, "rp_pair_lockdown", None)
            if pair_lockdown is None:
                raise NuggetException(
                    "This build's device engine cannot create a Remote "
                    "Pairing record over lockdown (it predates "
                    "sid_rp_pair_lockdown). Update GoldenNugget, or create "
                    "the record with idevice_pair (Remote pairing → Create "
                    "→ Validate → Save) and import it in GoldenNugget "
                    "Mobile. A classic lockdown record will not be accepted "
                    "by the app on iOS 17+.")
            timeout_ms = int(timeout * 1000) if timeout and timeout > 0 else 30000
            peer = await asyncio.to_thread(
                pair_lockdown, host, pairing, timeout_ms)
        # Persist the engine's record (keys rotated by pair-setup, alt_irk
        # stored) as the cache the next run pair-verifies with.
        pairing.write(str(target))
        xml = mobile_remote_pairing_xml(plistlib.loads(pairing.to_bytes()))
    finally:
        try:
            pairing.close()
        except Exception:
            pass
    log.info("RemotePairing record for %s (%s) written to %s",
             (peer.name if peer else "") or udid,
             (peer.model if peer else "") or "?", target)
    return {
        "path": str(target),
        "xml": xml,
        "name": (peer.name if peer else "") or "",
        "model": (peer.model if peer else "") or "",
        "udid": (peer.udid if peer else "") or udid,
    }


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
      exists — so the WHOLE container is vended (``vend_container``) and the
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
            await house.vend_container(bundle_id)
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
