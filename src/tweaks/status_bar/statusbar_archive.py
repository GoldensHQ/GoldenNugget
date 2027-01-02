"""
status bar archive.
It's there because iOS 27+ SpringBoard unarchives StatusBarOverrides.archive instead of reading
the classic binary struct. HomeDomain file, delivered by a normal restore.
Each hide entry needs its exact SystemStatus subclass; a wrong class crash-loops SpringBoard.
"""
import plistlib

ARCHIVE_PATH = "/Library/SpringBoard/StatusBarOverrides.archive"
ARCHIVE_DOMAIN = "HomeDomain"
MAX_CARRIER_LENGTH, MAX_BADGE_LENGTH, MAX_BARS, MAX_WIFI_BARS, MAX_TEXT_LENGTH = 64, 8, 5, 3, 64

_RECORD_CLASS = "_SBSystemStatusStatusBarOverridesArchiveRecord"
_CELLULAR_CLASS, _STRING_CLASS, _BATTERY_CLASS = "STStatusBarDataCellularEntry", "STStatusBarDataStringEntry", "STStatusBarDataBatteryEntry"
_WIFI_CLASS, _ENTRY_CLASS, _LOCATION_CLASS = "STStatusBarDataWifiEntry", "STStatusBarDataEntry", "STStatusBarDataLocationEntry"
_BOOL_CLASS, _QUIET_MODE_CLASS, _BLUETOOTH_CLASS = "STStatusBarDataBoolEntry", "STStatusBarDataQuietModeEntry", "STStatusBarDataBluetoothEntry"

# class chains (must match SystemStatus exactly)
_CHAIN_BASE = ["STStatusBarDataEntry", "NSObject"]
_CELLULAR_CLASS_CHAIN = ["STStatusBarDataCellularEntry", "STStatusBarDataNetworkEntry",
                         "STStatusBarDataIntegerEntry", *_CHAIN_BASE]
_STRING_CLASS_CHAIN = [_STRING_CLASS, *_CHAIN_BASE]
_BATTERY_CLASS_CHAIN = [_BATTERY_CLASS, *_CHAIN_BASE]
_WIFI_CLASS_CHAIN = [_WIFI_CLASS, "STStatusBarDataNetworkEntry", "STStatusBarDataIntegerEntry", *_CHAIN_BASE]
_ENTRY_CLASS_CHAIN = [_ENTRY_CLASS, "NSObject"]
_LOCATION_CLASS_CHAIN = [_LOCATION_CLASS, *_CHAIN_BASE]
_BOOL_CLASS_CHAIN = [_BOOL_CLASS, *_CHAIN_BASE]
_QUIET_MODE_CLASS_CHAIN = [_QUIET_MODE_CLASS, "STStatusBarDataBoolImageEntry",
                           "STStatusBarDataImageEntry", *_CHAIN_BASE]
_BLUETOOTH_CLASS_CHAIN = [_BLUETOOTH_CLASS, *_CHAIN_BASE]

# signal-bar displayValue stays absent unless the user set one; type 0 hides the generation label
_ENTRY_DEFAULTS = {
    "badgeString": None, "callForwardingEnabled": False, "displayRawValue": 0, "enabled": True,
    "isBootstrapCellular": False, "lowDataModeActive": False, "numberSharingState": 0,
    "rawValue": 0, "showsSOSWhenDisabled": False, "sosAvailable": False, "status": 5,
    "suffixString": None, "type": 0, "wifiCallingEnabled": False,
}


def _class_def(classname, chain):
    return {"$classes": list(chain), "$classname": classname}


def _truncate(name):
    # "" is a blank override (hide the label); only None means unset
    return None if name is None else str(name)[:MAX_CARRIER_LENGTH]


def _truncate_badge(text):
    if text is None:
        return None
    return str(text).strip()[:MAX_BADGE_LENGTH] or None


def _text_entry_value(text):
    # "" keeps the entry so an enabled-but-blank override hides the text
    return None if text is None else str(text)[:MAX_TEXT_LENGTH]


def _int_in_range(value, low, high):
    if value is None:
        return None
    try:
        return max(low, min(high, int(value)))
    except (TypeError, ValueError):
        return None


def _bars(value):
    return _int_in_range(value, 0, MAX_BARS)


def _wifi_bars(value):
    return _int_in_range(value, 0, MAX_WIFI_BARS)


def build_archive(primary_carrier=None, secondary_carrier=None, primary_badge=None,
                  secondary_badge=None, primary_bars=None, secondary_bars=None,
                  primary_network_type=None, secondary_network_type=None, time_text=None,
                  battery_capacity=None, wifi_bars=None, breadcrumb=None, hide_bluetooth=False,
                  hide_alarm=False, hide_location=False, hide_rotation_lock=False,
                  hide_quiet_mode=False, hide_vpn=False, hide_ringer_silence=False) -> bytes:
    # carrier None -> entry omitted; "" -> hiding entry; a name -> normal override
    objects = ["$null"]
    pending_classes = []

    def add(value):
        objects.append(value)
        return plistlib.UID(len(objects) - 1)

    def add_entry(fields, classname, chain):
        entry = {"$class": None}
        entry.update(fields)
        uid = add(entry)
        pending_classes.append((uid, classname, chain))
        return uid

    # same object order as the stock archiver: root/data, payloads, classes, NSSet last
    data_obj = {"$class": None}
    root_obj = {"$class": None, "statusBarData": None, "suppressedBackgroundActivityIdentifiers": None}
    root = add(root_obj)
    root_obj["statusBarData"] = add(data_obj)

    def add_cellular(carrier, badge=None, bars=None, network_type=None):
        text = add(carrier)
        entry = dict(_ENTRY_DEFAULTS, string=text, crossfadeString=text)
        if badge:
            entry["badgeString"] = add(badge)
        if network_type is not None:
            entry["type"] = max(0, min(30, int(network_type)))
        count = _bars(bars)
        if count is not None:
            entry["displayValue"] = count
        return add_entry(entry, _CELLULAR_CLASS, _CELLULAR_CLASS_CHAIN)

    def add_string_entry(text):
        return add_entry({"enabled": True, "stringValue": add(text)}, _STRING_CLASS, _STRING_CLASS_CHAIN)

    primary, secondary = _truncate(primary_carrier), _truncate(secondary_carrier)
    if primary is not None:
        data_obj["cellularEntry"] = add_cellular(
            primary, _truncate_badge(primary_badge), primary_bars, primary_network_type)
    if secondary is not None:
        data_obj["secondaryCellularEntry"] = add_cellular(
            secondary, _truncate_badge(secondary_badge), secondary_bars, secondary_network_type)
    time_value = _text_entry_value(time_text)
    if time_value is not None:
        data_obj["timeEntry"] = data_obj["shortTimeEntry"] = add_string_entry(time_value)
    capacity = _int_in_range(battery_capacity, 0, 100)
    if capacity is not None:
        data_obj["mainBatteryEntry"] = add_entry(
            {"capacity": capacity, "detailString": plistlib.UID(0), "enabled": True,
             "prominentlyShowsDetailString": 0, "saverModeActive": 0, "state": 0},
            _BATTERY_CLASS, _BATTERY_CLASS_CHAIN)
    wifi_value = _wifi_bars(wifi_bars)
    if wifi_value is not None:
        data_obj["wifiEntry"] = add_entry(
            {"displayRawValue": 0, "displayValue": wifi_value, "enabled": True,
             "lowDataModeActive": False, "rawValue": wifi_value, "status": 5,
             "string": plistlib.UID(0), "type": 0}, _WIFI_CLASS, _WIFI_CLASS_CHAIN)
    crumb = _text_entry_value(breadcrumb)
    if crumb is not None:
        data_obj["backNavigationEntry"] = add_string_entry(crumb)

    # per-icon hides use the exact SystemStatus subclass of that icon
    hides = (
        ("vpnEntry", hide_vpn, {"enabled": False}, _ENTRY_CLASS, _ENTRY_CLASS_CHAIN),
        ("locationEntry", hide_location, {"enabled": False, "type": 0}, _LOCATION_CLASS, _LOCATION_CLASS_CHAIN),
        ("rotationLockEntry", hide_rotation_lock, {"enabled": False}, _ENTRY_CLASS, _ENTRY_CLASS_CHAIN),
        ("alarmEntry", hide_alarm, {"enabled": False}, _ENTRY_CLASS, _ENTRY_CLASS_CHAIN),
        ("quietModeEntry", hide_quiet_mode, {"boolValue": False, "enabled": False,
         "focusName": plistlib.UID(0), "imageName": plistlib.UID(0)}, _QUIET_MODE_CLASS, _QUIET_MODE_CLASS_CHAIN),
        ("bluetoothEntry", hide_bluetooth, {"batteryEntry": plistlib.UID(0), "enabled": False, "state": 0},
         _BLUETOOTH_CLASS, _BLUETOOTH_CLASS_CHAIN),
        ("ringerSilenceEntry", hide_ringer_silence, {"boolValue": False, "enabled": False},
         _BOOL_CLASS, _BOOL_CLASS_CHAIN),
    )
    for key, hide, fields, classname, chain in hides:
        if hide:
            data_obj[key] = add_entry(fields, classname, chain)

    class_uids = {}
    for entry_uid, classname, chain in pending_classes:
        if classname not in class_uids:
            class_uids[classname] = add(_class_def(classname, chain))
        objects[entry_uid.data]["$class"] = class_uids[classname]
    data_obj["$class"] = add(_class_def("STStatusBarData", ["STStatusBarData", "NSObject"]))
    set_class = add(_class_def("NSSet", ["NSSet", "NSObject"]))
    root_obj["$class"] = add(_class_def(_RECORD_CLASS, [_RECORD_CLASS, "NSObject"]))
    root_obj["suppressedBackgroundActivityIdentifiers"] = add({"$class": set_class, "NS.objects": []})
    return plistlib.dumps({"$archiver": "NSKeyedArchiver", "$version": 100000,
                           "$top": {"root": plistlib.UID(root.data)}, "$objects": objects},
                          fmt=plistlib.FMT_BINARY)


def build_reset_archive() -> bytes:
    return build_archive(None, None)


def status_bar_data(payload: bytes):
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
