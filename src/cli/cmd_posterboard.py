"""PosterBoard wallpaper converter.

Exposes :mod:`src.tweaks.posterboard.posterboard_converter` through the unified
``GoldenNugget`` CLI. The converter's own argument parser is reused verbatim,
so every option it supports (``--out``, ``--screen``, ``--max-multiplier``,
``--dry-run``) keeps working.
"""


def add_parser(subp, name="posterboard"):
    import argparse

    parser = subp.add_parser(
        name,
        help="Convert legacy PosterBoard wallpapers (.tendies) to the modern shape",
        description="Convert a legacy .tendies archive or extracted descriptor tree "
                    "to the modern iOS 27 PosterBoard shape (depth-capable Clownfish).",
    )
    parser.add_argument(
        "args", nargs=argparse.REMAINDER,
        help='converter arguments (an optional leading "convert" is accepted)',
    )
    parser.set_defaults(func=run)
    return parser


def run(args):
    from src.cli.output import set_result
    from src.tweaks.posterboard import posterboard_converter as conv

    argv = list(getattr(args, "args", None) or [])
    if argv and argv[0] == "convert":
        argv = argv[1:]
    code = conv.main(argv)
    set_result({"exit_code": int(code or 0)})
    return int(code or 0)


def main(argv=None):
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="sub", required=True)
    add_parser(sub)
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    import sys

    raise SystemExit(main(sys.argv[1:]))