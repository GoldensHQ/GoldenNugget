"""
apply wallpaper but from cli
"""

import argparse
import os
import sys


def _qapp():
    from PySide6.QtCore import QCoreApplication
    from PySide6.QtWidgets import QApplication

    from src.utils.paths import APP_NAME
    # Qt's QStandardPaths caches (qmlcache, qtpipelinecache-*) must land in
    # gnugget, not in the legacy GoldenNugget tree.
    QCoreApplication.setOrganizationDomain("com.leemin")
    QCoreApplication.setOrganizationName("")
    QCoreApplication.setApplicationName(APP_NAME)
    return QApplication.instance() or QApplication(sys.argv)


def _pick_udid(dm, manager_settings, update_label, show_alert) -> str:
    from src.cli.prompt import choose

    udid = dm.get_current_device_udid()
    if udid:
        return udid
    dm.get_devices(manager_settings, show_alert=show_alert)
    udid = dm.get_current_device_udid()
    if udid:
        return udid
    from src.cli.restore_cache import _list_connected_devices
    devs = _list_connected_devices()
    if len(devs) == 1:
        return devs[0]
    if len(devs) > 1:
        return choose("Multiple devices connected. Pick one:", devs)
    raise RuntimeError("No device connected.")


def apply_one_tendie(tendie: str, udid: str = None, list_devices: bool = False) -> int:
    from src.cli.output import set_result
    from src.cli.progress import ProgressBar
    from src.controllers.settings import Settings
    from src.devicemanagement.device_manager import DeviceManager
    from src.tweaks.tweaks import TweakID, tweaks

    _qapp()
    settings = Settings("settings")
    dm = DeviceManager()

    def show_alert(msg):
        if msg is None:
            return
        print(f"[{getattr(msg, 'title', '') or 'Alert'}] "
              f"{getattr(msg, 'txt', msg)}", file=sys.stderr)

    if list_devices:
        return _list_devices(dm, settings, show_alert)

    resolved = udid or _pick_udid(dm, settings, lambda _text: None, show_alert)
    if not resolved:
        print("ERROR: No device connected!", file=sys.stderr)
        return 1

    print("Device:", dm.get_current_device_name(), dm.get_current_device_version(),
          dm.get_current_device_build(), file=sys.stderr)

    if not os.path.exists(tendie):
        print("ERROR: tendie not found:", tendie, file=sys.stderr)
        return 1

    pb = tweaks[TweakID.PosterBoard]
    # A fresh PosterBoard database is fetched from the device (via the "Fetch
    # Database File" backup) right before the apply in _apply_changes, so no
    # manual fetch is needed here.
    pb.config_manager.update_for_saved_database(resolved)

    added = pb.add_tendie(tendie)
    print("Tendie added:", added, "| descriptors:", pb.get_descriptor_count(),
          file=sys.stderr)
    if not added:
        print("ERROR: failed to add tendie", file=sys.stderr)
        return 1

    bar = ProgressBar()
    dm.operation_stage_callback = bar.set_stage
    dm.afc_progress_callback = bar.set_afc
    try:
        success = dm.apply_changes(update_label=bar.update, show_alert=show_alert)
    finally:
        bar.finish()
    set_result(dict(applied=success is True, udid=resolved, tendie=tendie))
    print("Apply finished." if success is True else "Apply failed or stopped.")
    return 0 if success is True else 1


def _list_devices(dm, settings, show_alert) -> int:
    dm.get_devices(settings, show_alert=show_alert)
    if not getattr(dm, "devices", None):
        print("No devices connected.")
        return 1
    for i, d in enumerate(getattr(dm, "devices", [])):
        print(f"{i}: {getattr(d, 'name', '?')}  "
              f"{getattr(d, 'version', '?')} ({getattr(d, 'build', '?')})  "
              f"{getattr(d, 'udid', '?')}")
    return 0


def _add_arguments(parser):
    parser.add_argument("tendie", nargs="?", default=None,
                        help="path to the .tendies wallpaper (default: prompt)")
    parser.add_argument("--udid", default=None, help="target device UDID")
    parser.add_argument("--list", action="store_true",
                        help="list connected devices and exit")
    return parser


def add_parser(subp):
    parser = subp.add_parser(
        "apply-wallpaper",
        help="Apply a .tendies wallpaper to the device",
        description="Apply a single .tendies wallpaper to a connected iOS device.",
    )
    _add_arguments(parser)
    parser.set_defaults(func=run)
    return parser


def run(args) -> int:
    tendie = args.tendie
    if not tendie and not args.list:
        from src.cli.prompt import ask
        tendie = ask("Path to .tendies wallpaper: ")
        if not tendie:
            print("No tendie selected.", file=sys.stderr)
            return 1
    return apply_one_tendie(tendie, udid=args.udid, list_devices=args.list)


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(
        description="Apply a .tendies wallpaper to a connected iOS device.")
    _add_arguments(parser)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
