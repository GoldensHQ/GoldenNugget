"""CLI output: one YAML document on stdout, human progress on stderr.

human logs, prompts and the progress bar go to stderr so stdout stays a clean
machine-readable document (YAML by default, JSON with --json).
"""

import io
import json
import sys
from contextlib import redirect_stderr, redirect_stdout
from contextvars import ContextVar
from pathlib import Path

import yaml

from src.cli import prompt as cli_prompt

_result = ContextVar("cli_result", default=None)
_json_mode = ContextVar("cli_json_mode", default=False)

_GLOBAL_FLAGS = {"--json", "--yaml", "--yes", "-y", "--no-input"}
_HELP_FLAGS = {"-h", "--help", "--usage"}


def is_json() -> bool:
    return _json_mode.get()


def set_result(data):
    _result.set(data)


class _TailWriter(io.TextIOBase):
    def __init__(self, stream):
        self.stream, self.tail = stream, ""

    def write(self, text):
        self.tail = (self.tail + text)[-16384:]
        return self.stream.write(text)

    def flush(self):
        self.stream.flush()


def _clean(value):
    if isinstance(value, dict):
        return {str(key): _clean(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_clean(item) for item in value]
    if isinstance(value, (set, frozenset)):
        return sorted(_clean(item) for item in value)
    if isinstance(value, Path):
        return str(value)
    if isinstance(value, (str, int, float, bool)) or value is None:
        return value
    return str(value)


def _split_globals(argv):
    separator = argv.index("--") if "--" in argv else len(argv)
    head, tail = argv[:separator], argv[separator:]
    json_mode = "--json" in head
    yes = "--yes" in head or "-y" in head
    no_input = "--no-input" in head
    clean = [arg for arg in head if arg not in _GLOBAL_FLAGS]
    return clean + tail, json_mode, yes, no_input


def run_cli(argv, dispatch):
    argv, json_mode, yes, no_input = _split_globals(list(argv))
    separator = argv.index("--") if "--" in argv else len(argv)
    if any(arg in _HELP_FLAGS for arg in argv[:separator]):
        return dispatch(argv)

    token = _result.set(None)
    mode_token = _json_mode.set(json_mode)
    prompt_tokens = cli_prompt.configure(yes=yes, no_input=no_input)
    output = _TailWriter(sys.stderr)
    error = None
    code = 0
    try:
        with redirect_stdout(output), redirect_stderr(output):
            try:
                if not argv:
                    from main_app import main as gui_main
                    code = gui_main() or 0
                else:
                    code = dispatch(argv) or 0
            except SystemExit as exc:
                code = exc.code if isinstance(exc.code, int) else 1
                error = str(exc) if exc.code and not isinstance(exc.code, int) else None
            except KeyboardInterrupt:
                code, error = 130, "Interrupted."
            except Exception as exc:
                code, error = 1, f"{type(exc).__name__}: {exc}"
        data = _result.get()
        if data is None:
            data = {"output": output.tail.strip()}
        if code and error is None:
            error = output.tail.strip()[-4000:] or "Command failed."
        envelope = {
            "command": argv[0] if argv else None,
            "success": code == 0,
            "exit_code": code,
            "data": _clean(data),
            "error": error,
        }
        if json_mode:
            print(json.dumps(envelope, ensure_ascii=False))
        else:
            print(yaml.safe_dump(envelope, sort_keys=False, allow_unicode=True,
                                 width=100).rstrip())
        return code
    finally:
        _result.reset(token)
        _json_mode.reset(mode_token)
        cli_prompt.reset(prompt_tokens)
