"""GoldenNugget unified CLI.

the top-level ``nugget_cli.py`` shim calls :func:`main`; every command lives
in its own ``cmd_*`` module and output is YAML on stdout (``--json`` for JSON).
"""

import sys


def _is_gui_invocation(argv: list) -> bool:
    """True for arguments the GUI entry point (main_app) understands."""
    first = argv[0]
    if first in ("-m", "--test-mode", "--debug"):
        return True
    return first.endswith((".py", ".tendies", ".batter"))


def _build_parser():
    import argparse

    from src.cli import (
        apply_wallpaper,
        cmd_apply,
        cmd_backup,
        cmd_daemons,
        cmd_devices,
        cmd_diagnostics,
        cmd_hotload,
        cmd_posterboard,
        cmd_preset,
        cmd_reset,
        cmd_tweaks,
        cmd_wallpaper,
        restore_cache,
        skip_setup,
    )

    parser = argparse.ArgumentParser(
        prog="GoldenNugget",
        description=(
            "GoldenNugget command line. Runs the GUI when called with no "
            "command. Results print as YAML on stdout; logs, prompts and the "
            "progress bar print on stderr."
        ),
        epilog=(
            "Global flags: --json (JSON instead of YAML), -y/--yes (skip "
            "confirmations), --no-input (never prompt)."
        ),
    )
    sub = parser.add_subparsers(dest="command", required=True, metavar="<command>")
    for module in (cmd_devices, cmd_tweaks, cmd_daemons, cmd_preset,
                   cmd_apply, cmd_reset, cmd_hotload, cmd_backup,
                   cmd_diagnostics, cmd_wallpaper, cmd_posterboard,
                   apply_wallpaper, restore_cache, skip_setup):
        module.add_parser(sub)
    restore_cache.add_parser(sub, name="restore", help="Alias for restore-cache")
    return parser


def _dispatch(argv: list) -> int:
    argv = ["--help" if arg == "--usage" else arg for arg in argv]
    if not argv:
        from main_app import main as gui_main
        return gui_main()
    if _is_gui_invocation(argv):
        from main_app import main as gui_main
        return gui_main()
    parser = _build_parser()
    try:
        args = parser.parse_args(argv)
    except SystemExit as exc:
        return int(exc.code or 0)
    return args.func(args)


def dispatch(argv: list) -> int:
    from src.cli.output import run_cli
    return run_cli(argv, _dispatch)


def main() -> int:
    import multiprocessing
    multiprocessing.freeze_support()
    return dispatch(list(sys.argv[1:]))
