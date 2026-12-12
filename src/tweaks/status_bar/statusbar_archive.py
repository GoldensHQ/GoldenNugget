"""iOS 27+ ``StatusBarOverrides.archive`` writer.

Starting with iOS 27 SpringBoard no longer reads the classic binary
``statusBarOverrides`` struct (and the ``SpeakeasyNewStatusBar`` feature flag
in ``FeatureFlags/Settings.plist`` cannot be written by a restore at all).
Instead it unarchives an ``NSKeyedArchiver`` binary property list from
``/var/mobile/Library/SpringBoard/StatusBarOverrides.archive``:

    _SBSystemStatusStatusBarOverridesArchiveRecord
      +-- statusBarData : STStatusBarData
      |     +-- cellularEntry          : STStatusBarDataCellularEntry
      |     +-- secondaryCellularEntry : STStatusBarDataCellularEntry
      |     +-- timeEntry / shortTimeEntry : STStatusBarDataStringEntry
      |     +-- mainBatteryEntry       : STStatusBarDataBatteryEntry
      |     +-- wifiEntry              : STStatusBarDataWifiEntry
      |     +-- backNavigationEntry    : STStatusBarDataStringEntry
      |     +-- disabled icons (vpnEntry, locationEntry, rotationLockEntry,
      |         alarmEntry, quietModeEntry, bluetoothEntry, ringerSilenceEntry)
      +-- suppressedBackgroundActivityIdentifiers : NSSet (empty)

The file lives in **HomeDomain**, the same domain the iOS 26 classic path
writes, so it is delivered by the normal backup restore -- no exploit and no
out-of-band channel is involved.

Each disabled icon must carry its exact ``SystemStatus`` subclass, never the
base ``STStatusBarDataEntry``: SpringBoard crash-loops when the subclasses are
mixed up (Facet 0.1.5 hit this with the location, quiet-mode and ringer
entries). The subclass names and field sets below follow Facet's writer
(GPL-3.0, ``Sources/Core/StatusBarArchive.swift``).

Scope: carrier name, service badge, signal-bar count, fixed network badge,
clock text, battery percentage, Wi-Fi bars, breadcrumb title and the
per-icon hides that SystemStatus models an entry for. Network type is a
visual override only; it cannot change the radio connection or track live
LTE/5G transitions. An *enabled* carrier override with a blank name writes
the entry with an empty string, which replaces the live entry and draws no
text at all -- the OG Nugget "enabled with no input hides the label"
behaviour (issue #83); spaces or blank unicode instead render a literal gap.

Signal bars are optional: omit ``displayValue`` unless the user explicitly
selects a count, including an explicit zero. Network type defaults to
0 (no generation badge) unless explicitly selected; there is no supported
dynamic network-type sentinel.

Failure mode is safe by design: when the record decodes empty SpringBoard
removes the file itself and the stock carrier names come back, so a rejected
archive degrades to "no override" instead of a broken status bar.

Pure stdlib on purpose -- ``src.tweaks`` is imported by the tweak loader and
must not drag in the pymobiledevice3-backed ``src.restore`` package.
"""

import plistlib

# HomeDomain path of the archive, relative to /var/mobile.
ARCHIVE_PATH = "/Library/SpringBoard/StatusBarOverrides.archive"
ARCHIVE_DOMAIN = "HomeDomain"

# The record refuses to render anything longer, so cut here rather than let
# SpringBoard silently drop the whole override.
MAX_CARRIER_LENGTH = 64

# The badge is a small SIM slot glyph ("P", "1", "2"), not free text.
MAX_BADGE_LENGTH = 8

# Signal-bar count accepted for ``displayValue``. The classic tweak allowed
# 0-5 through the UI; iOS itself only draws 0-4, so 5 is clamped.
MAX_BARS = 5

# iOS draws at most three Wi-Fi bars.
MAX_WIFI_BARS = 3

# Clock text and breadcrumb title fit the STStatusBarDataStringEntry field.
MAX_TEXT_LENGTH = 64

_RECORD_CLASS = "_SBSystemStatusStatusBarOverridesArchiveRecord"
_CELLULAR_CLASS = "STStatusBarDataCellularEntry"
_CELLULAR_CLASS_CHAIN = [
    "STStatusBarDataCellularEntry",
    "STStatusBarDataNetworkEntry",
    "STStatusBarDataIntegerEntry",
    "STStatusBarDataEntry",
    "NSObject",
]
_STRING_CLASS = "STStatusBarDataStringEntry"
_STRING_CLASS_CHAIN = [
    "STStatusBarDataStringEntry",
    "STStatusBarDataEntry",
    "NSObject",
]
_BATTERY_CLASS = "STStatusBarDataBatteryEntry"
_BATTERY_CLASS_CHAIN = [
    "STStatusBarDataBatteryEntry",
    "STStatusBarDataEntry",
    "NSObject",
]
_WIFI_CLASS = "STStatusBarDataWifiEntry"
_WIFI_CLASS_CHAIN = [
    "STStatusBarDataWifiEntry",
    "STStatusBarDataNetworkEntry",
    "STStatusBarDataIntegerEntry",
    "STStatusBarDataEntry",
    "NSObject",
]
_ENTRY_CLASS = "STStatusBarDataEntry"
_ENTRY_CLASS_CHAIN = ["STStatusBarDataEntry", "NSObject"]
_LOCATION_CLASS = "STStatusBarDataLocationEntry"
_LOCATION_CLASS_CHAIN = [
    "STStatusBarDataLocationEntry",
    "STStatusBarDataEntry",
    "NSObject",
]
_BOOL_CLASS = "STStatusBarDataBoolEntry"
_BOOL_CLASS_CHAIN = [
    "STStatusBarDataBoolEntry",
    "STStatusBarDataEntry",
    "NSObject",
]
_QUIET_MODE_CLASS = "STStatusBarDataQuietModeEntry"
_QUIET_MODE_CLASS_CHAIN = [
    "STStatusBarDataQuietModeEntry",
    "STStatusBarDataBoolImageEntry",
    "STStatusBarDataImageEntry",
    "STStatusBarDataEntry",
    "NSObject",
]
_BLUETOOTH_CLASS = "STStatusBarDataBluetoothEntry"
_BLUETOOTH_CLASS_CHAIN = [
    "STStatusBarDataBluetoothEntry",
    "STStatusBarDataEntry",
    "NSObject",
]

# Cellular-entry rendering defaults. Signal-bar displayValue is deliberately
# absent; add it only for an explicit user override. Network type 0 suppresses
# the generation label rather than requesting live network-type passthrough.
# An explicit network-type selection replaces that default.
_ENTRY_DEFAULTS = {
    "badgeString": None,
    "callForwardingEnabled": False,
    "displayRawValue": 0,
    "enabled": True,
    "isBootstrapCellular": False,
    "lowDataModeActive": False,
    "numberSharingState": 0,
    "rawValue": 0,
    "showsSOSWhenDisabled": False,
    "sosAvailable": False,
    "status": 5,
    "suffixString": None,
    "type": 0,
    "wifiCallingEnabled": False,
}


def _class_def(classname, chain):
    return {"$classes": list(chain), "$classname": classname}


def _truncate(name):
    # An explicit "" is a blank override (hide the label entirely, issue #83):
    # keep it as "" so build_archive writes a hiding entry instead of
    # collapsing the override into the reset record. Only None means unset.
    if name is None:
        return None
    return str(name)[:MAX_CARRIER_LENGTH]


def _truncate_badge(text):
    """Trim a service badge to the glyph length iOS will draw."""
    if text is None:
        return None
    text = str(text).strip()[:MAX_BADGE_LENGTH]
    return text or None


def _text_entry_value(text):
    """Clock / breadcrumb text: only ``None`` means "no entry".

    An explicit "" keeps the entry so an enabled-but-blank override hides the
    text (the same "enabled with no input = hidden" rule as the carrier name).
    """
    if text is None:
        return None
    return str(text)[:MAX_TEXT_LENGTH]


def _int_in_range(value, low, high):
    if value is None:
        return None
    try:
        value = int(value)
    except (TypeError, ValueError):
        return None
    return max(low, min(high, value))


def _bars(value):
    """Clamp an explicit bar count; absent or invalid input stays omitted."""
    return _int_in_range(value, 0, MAX_BARS)


def _wifi_bars(value):
    return _int_in_range(value, 0, MAX_WIFI_BARS)


def build_archive(
    primary_carrier=None,
    secondary_carrier=None,
    primary_badge=None,
    secondary_badge=None,
    primary_bars=None,
    secondary_bars=None,
    primary_network_type=None,
    secondary_network_type=None,
    time_text=None,
    battery_capacity=None,
    wifi_bars=None,
    breadcrumb=None,
    hide_bluetooth=False,
    hide_alarm=False,
    hide_location=False,
    hide_rotation_lock=False,
    hide_quiet_mode=False,
    hide_vpn=False,
    hide_ringer_silence=False,
) -> bytes:
    """Build the ``StatusBarOverrides.archive`` payload.

    Three carrier-name states:
    - ``None`` — the entry is omitted. With no other override set this returns
      the *reset* record: a structurally valid archive whose status-bar data
      carries no entries, which SpringBoard decodes as "no overrides" and then
      unlinks.
    - ``""`` — a *hiding* entry: the cellular entry is still written, but with
      an empty string, so the whole live entry is replaced and the label draws
      nothing (no glyphs, no gap -- the OG Nugget "enabled with no input
      hides the label" behaviour restored, issue #83).
    - a name — the normal name override.

    ``primary_badge``/``secondary_badge`` become the entry ``badgeString`` and
    ``primary_bars``/``secondary_bars`` its ``displayValue``; ``None`` keeps
    badge unset and omits the signal-bar key. ``time_text``,
    ``battery_capacity``, ``wifi_bars`` and ``breadcrumb`` add their own
    entries when set; the ``hide_*`` flags add a disabled entry of the exact
    SystemStatus subclass for that icon.
    """
    primary = _truncate(primary_carrier)
    secondary = _truncate(secondary_carrier)

    objects = ["$null"]

    def add(value):
        objects.append(value)
        return plistlib.UID(len(objects) - 1)

    # (entry UID, class name, class chain) -> the class object is written once
    # at the end, after every payload object.
    pending_classes = []

    def add_entry(fields, classname, chain):
        entry = {"$class": None}
        entry.update(fields)
        uid = add(entry)
        pending_classes.append((uid, classname, chain))
        return uid

    # Laid out the way the stock archiver writes it: root and status-bar data
    # first, then the payload objects, then every class definition, and the
    # NSSet instance last. Object order carries no meaning to the unarchiver,
    # but matching it keeps our bytes diffable against a real device dump.
    data_obj = {"$class": None}
    root_obj = {
        "$class": None,
        "statusBarData": None,
        "suppressedBackgroundActivityIdentifiers": None,
    }
    root = add(root_obj)
    data_uid = add(data_obj)
    root_obj["statusBarData"] = data_uid

    def add_cellular(carrier, badge=None, bars=None, network_type=None):
        # `string` and `crossfadeString` reference one shared string object,
        # the same way the stock archiver deduplicates them.
        text = add(carrier)
        entry = dict(_ENTRY_DEFAULTS)
        entry["string"] = text
        entry["crossfadeString"] = text
        # The badge is its own string object, referenced only by badgeString.
        if badge:
            entry["badgeString"] = add(badge)
        if network_type is not None:
            entry["type"] = max(0, min(30, int(network_type)))
        count = _bars(bars)
        if count is not None:
            entry["displayValue"] = count
        return add_entry(entry, _CELLULAR_CLASS, _CELLULAR_CLASS_CHAIN)

    def add_string_entry(text):
        return add_entry(
            {"enabled": True, "stringValue": add(text)},
            _STRING_CLASS,
            _STRING_CLASS_CHAIN,
        )

    entries = []
    if primary is not None:
        entry_uid = add_cellular(
            primary, _truncate_badge(primary_badge), primary_bars, primary_network_type
        )
        data_obj["cellularEntry"] = entry_uid
        entries.append(entry_uid)
    if secondary is not None:
        entry_uid = add_cellular(
            secondary, _truncate_badge(secondary_badge), secondary_bars, secondary_network_type
        )
        data_obj["secondaryCellularEntry"] = entry_uid
        entries.append(entry_uid)

    time_value = _text_entry_value(time_text)
    if time_value is not None:
        # Both keys share one entry, the way SpringBoard stores the time.
        entry_uid = add_string_entry(time_value)
        data_obj["timeEntry"] = entry_uid
        data_obj["shortTimeEntry"] = entry_uid
        entries.append(entry_uid)

    capacity = _int_in_range(battery_capacity, 0, 100)
    if capacity is not None:
        data_obj["mainBatteryEntry"] = add_entry(
            {
                "capacity": capacity,
                "detailString": plistlib.UID(0),
                "enabled": True,
                "prominentlyShowsDetailString": 0,
                "saverModeActive": 0,
                "state": 0,
            },
            _BATTERY_CLASS,
            _BATTERY_CLASS_CHAIN,
        )

    wifi_value = _wifi_bars(wifi_bars)
    if wifi_value is not None:
        data_obj["wifiEntry"] = add_entry(
            {
                "displayRawValue": 0,
                "displayValue": wifi_value,
                "enabled": True,
                "lowDataModeActive": False,
                "rawValue": wifi_value,
                "status": 5,
                "string": plistlib.UID(0),
                "type": 0,
            },
            _WIFI_CLASS,
            _WIFI_CLASS_CHAIN,
        )

    crumb = _text_entry_value(breadcrumb)
    if crumb is not None:
        data_obj["backNavigationEntry"] = add_string_entry(crumb)

    # Per-icon hides. Each class is the exact SystemStatus subclass of that
    # icon; a base STStatusBarDataEntry for the wrong icon crash-loops
    # SpringBoard.
    if hide_vpn:
        data_obj["vpnEntry"] = add_entry(
            {"enabled": False}, _ENTRY_CLASS, _ENTRY_CLASS_CHAIN)
    if hide_location:
        data_obj["locationEntry"] = add_entry(
            {"enabled": False, "type": 0}, _LOCATION_CLASS, _LOCATION_CLASS_CHAIN)
    if hide_rotation_lock:
        data_obj["rotationLockEntry"] = add_entry(
            {"enabled": False}, _ENTRY_CLASS, _ENTRY_CLASS_CHAIN)
    if hide_alarm:
        data_obj["alarmEntry"] = add_entry(
            {"enabled": False}, _ENTRY_CLASS, _ENTRY_CLASS_CHAIN)
    if hide_quiet_mode:
        data_obj["quietModeEntry"] = add_entry(
            {
                "boolValue": False,
                "enabled": False,
                "focusName": plistlib.UID(0),
                "imageName": plistlib.UID(0),
            },
            _QUIET_MODE_CLASS,
            _QUIET_MODE_CLASS_CHAIN,
        )
    if hide_bluetooth:
        data_obj["bluetoothEntry"] = add_entry(
            {"batteryEntry": plistlib.UID(0), "enabled": False, "state": 0},
            _BLUETOOTH_CLASS,
            _BLUETOOTH_CLASS_CHAIN,
        )
    if hide_ringer_silence:
        data_obj["ringerSilenceEntry"] = add_entry(
            {"boolValue": False, "enabled": False},
            _BOOL_CLASS,
            _BOOL_CLASS_CHAIN,
        )

    class_uids = {}
    for entry_uid, classname, chain in pending_classes:
        if classname not in class_uids:
            class_uids[classname] = add(_class_def(classname, chain))
        objects[entry_uid.data]["$class"] = class_uids[classname]

    data_obj["$class"] = add(_class_def("STStatusBarData", ["STStatusBarData", "NSObject"]))
    set_class = add(_class_def("NSSet", ["NSSet", "NSObject"]))
    root_obj["$class"] = add(_class_def(_RECORD_CLASS, [_RECORD_CLASS, "NSObject"]))
    root_obj["suppressedBackgroundActivityIdentifiers"] = add({"$class": set_class, "NS.objects": []})

    return plistlib.dumps({
        "$archiver": "NSKeyedArchiver",
        "$version": 100000,
        "$top": {"root": plistlib.UID(root.data)},
        "$objects": objects,
    }, fmt=plistlib.FMT_BINARY)


def build_reset_archive() -> bytes:
    """Archive with no entries -- clears any applied status bar override."""
    return build_archive(None, None)


def status_bar_data(payload: bytes):
    """Return the decoded ``STStatusBarData`` instance of an archive.

    Follows ``$top.root`` -> ``statusBarData`` the same way SpringBoard's
    unarchiver does. Raises ``ValueError`` if the payload is not a usable
    status-bar override archive.
    """
    archive = plistlib.loads(payload)
    if archive.get("$archiver") != "NSKeyedArchiver":
        raise ValueError("not an NSKeyedArchiver payload")
    objects = archive["$objects"]
    root = objects[archive["$top"]["root"].data]
    if objects[root["$class"].data]["$classname"] != _RECORD_CLASS:
        raise ValueError("unexpected root class")
    data = objects[root["statusBarData"].data]
    if objects[data["$class"].data]["$classname"] != "STStatusBarData":
        raise ValueError("unexpected statusBarData class")
    return data, objects


def carrier_names(payload: bytes):
    """Return ``(primary, secondary)`` carrier names held by an archive.

    An unset entry reads back ``None``; a blank (hiding) entry reads back
    ``""``.
    """
    data, objects = status_bar_data(payload)

    def read(key):
        uid = data.get(key)
        if not isinstance(uid, plistlib.UID):
            return None
        entry = objects[uid.data]
        if not isinstance(entry, dict):
            return None
        string = entry.get("string")
        if not isinstance(string, plistlib.UID):
            return None
        value = objects[string.data]
        return value if isinstance(value, str) else None

    return read("cellularEntry"), read("secondaryCellularEntry")


def carrier_overrides(payload: bytes):
    """Return ``{primary: (name, badge, bars), secondary: (...)}`` for tests.

    Every value is taken back out of the encoded plist, so this doubles as a
    round-trip check that the fields really landed where SpringBoard will
    look for them.
    """
    data, objects = status_bar_data(payload)
    found = {}

    def read(key):
        uid = data.get(key)
        if not isinstance(uid, plistlib.UID):
            return None
        entry = objects[uid.data]
        if not isinstance(entry, dict):
            return None

        def string(field):
            ref = entry.get(field)
            if not isinstance(ref, plistlib.UID):
                return None
            value = objects[ref.data]
            # UID 0 is the archiver's "$null" sentinel, i.e. an unset string.
            return value if isinstance(value, str) and value != "$null" else None

        bars = entry.get("displayValue")
        return string("string"), string("badgeString"), (
            bars if isinstance(bars, int) else None
        )

    found["primary"] = read("cellularEntry")
    found["secondary"] = read("secondaryCellularEntry")
    return found


def class_names(payload: bytes):
    """Return ``{entry key: class name}`` for every entry in the archive.

    Lets the UI/tools check that each disabled icon carries its exact
    SystemStatus subclass.
    """
    data, objects = status_bar_data(payload)
    found = {}
    for key, uid in data.items():
        if key == "$class" or not isinstance(uid, plistlib.UID):
            continue
        entry = objects[uid.data]
        if not isinstance(entry, dict):
            continue
        ref = entry.get("$class")
        if not isinstance(ref, plistlib.UID):
            continue
        found[key] = objects[ref.data].get("$classname")
    return found


def entry_fields(payload: bytes, key: str):
    """Return the scalar fields of one entry (UID references left as UIDs)."""
    data, objects = status_bar_data(payload)
    uid = data.get(key)
    if not isinstance(uid, plistlib.UID):
        return None
    return objects[uid.data]


def is_reset_archive(payload: bytes) -> bool:
    """True when the payload carries no status-bar entries at all."""
    try:
        data, _ = status_bar_data(payload)
    except (ValueError, KeyError, IndexError, TypeError):
        return False
    return not any(
        isinstance(uid, plistlib.UID)
        for key, uid in data.items() if key != "$class"
    )
