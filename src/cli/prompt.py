"""
go touch grass. this gonna be best interaction
"""

import getpass
import sys
from contextvars import ContextVar

_yes = ContextVar("cli_yes", default=False)
_no_input = ContextVar("cli_no_input", default=False)


def configure(*, yes: bool = False, no_input: bool = False):
    """Set the global prompt flags for the current command."""
    return _yes.set(yes), _no_input.set(no_input)


def reset(tokens):
    _yes.reset(tokens[0])
    _no_input.reset(tokens[1])


def interactive() -> bool:
    """True when a person can answer a prompt right now."""
    return (not _no_input.get() and sys.stdin is not None
            and sys.stdin.isatty() and sys.stderr is not None)


def _write(text: str):
    sys.stderr.write(text)
    sys.stderr.flush()


def ask(label: str, default: str = "") -> str:
    """Ask for a line of text; returns ``default`` when not interactive."""
    if not interactive():
        return default
    _write(label)
    answer = sys.stdin.readline()
    if not answer:
        return default
    return answer.strip() or default


def confirm(question: str, default: bool = True) -> bool:
    """Yes/no question; non-interactive runs return ``default``."""
    if _yes.get():
        return True
    if not interactive():
        return default
    hint = " [Y/n] " if default else " [y/N] "
    while True:
        _write(question + hint)
        answer = sys.stdin.readline()
        if not answer:
            return default
        answer = answer.strip().lower()
        if not answer:
            return default
        if answer in ("y", "yes", "д", "да"):
            return True
        if answer in ("n", "no", "н", "нет"):
            return False


def choose(title: str, options, label_fn=lambda item: str(item), default=None):
    """Pick one option by number; returns default for non-interactive runs."""
    options = list(options)
    if not options:
        return None
    if len(options) == 1:
        return options[0]
    if not interactive():
        return options[0] if default is None else default
    _write(title + "\n")
    for index, option in enumerate(options, 1):
        _write(f"  {index}. {label_fn(option)}\n")
    while True:
        _write("> ")
        answer = sys.stdin.readline()
        if not answer:
            return options[0] if default is None else default
        answer = answer.strip()
        if not answer:
            return options[0] if default is None else default
        try:
            pick = int(answer)
        except ValueError:
            _write("Enter a number from the list.\n")
            continue
        if 1 <= pick <= len(options):
            return options[pick - 1]
        _write(f"Enter a number from 1 to {len(options)}.\n")


def password(label: str) -> str:
    """Read a password without echo; returns "" when not interactive."""
    if not interactive():
        return ""
    try:
        return getpass.getpass(label, stream=sys.stderr)
    except (EOFError, KeyboardInterrupt):
        return ""
