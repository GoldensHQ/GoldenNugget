"""skip setup via mobileconfigpane service (or what its called)"""

import argparse
import asyncio
import sys

from simpleidevice.lockdown import create_using_usbmux
from simpleidevice.services.mobile_config import MobileConfigService

from src.restore.skip_setup27 import SKIP_ALL_PANES


async def apply_skip_all_setup(udid: str | None = None):
    ld = await create_using_usbmux(serial=udid)
    try:
        async with MobileConfigService(lockdown=ld) as mcs:
            cloud_config = await mcs.get_cloud_configuration() or {}
            cloud_config["SkipSetup"] = list(SKIP_ALL_PANES)
            await mcs.set_cloud_configuration(cloud_config)
    finally:
        try:
            ld.close()
        except Exception:
            pass


def _add_arguments(parser):
    parser.add_argument("--udid", default=None, help="target device UDID")
    return parser


def add_parser(subp):
    parser = subp.add_parser(
        "skip-setup",
        help="Mark all iOS setup panes as completed",
        description="Mark all setup panes on a connected device as skipped.",
    )
    _add_arguments(parser)
    parser.set_defaults(func=run)
    return parser


def run(args) -> int:
    from src.cli.output import set_result
    from src.cli.prompt import choose
    from src.cli.restore_cache import _list_connected_devices

    udid = args.udid
    if not udid:
        connected = _list_connected_devices()
        if not connected:
            print("ERROR: no device connected. Pass --udid.", file=sys.stderr)
            return 1
        udid = choose("Multiple devices connected. Pick one:", connected) \
            if len(connected) > 1 else connected[0]
        print("Using UDID:", udid)
    asyncio.run(apply_skip_all_setup(udid))
    set_result(dict(skipped=True, udid=udid))
    print("Done: all setup panes marked as skipped.")
    return 0


def main(argv: list = None) -> int:
    parser = argparse.ArgumentParser(
        description="Skip all setup panes on a connected device.")
    _add_arguments(parser)
    args = parser.parse_args(sys.argv[1:] if argv is None else argv)
    return run(args)


if __name__ == "__main__":
    sys.exit(main())
