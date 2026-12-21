"""Global crash handling — parsing and reporting, deliberately Qt-free.

This module owns everything about an uncaught exception that does not need a
widget: the classification used for the friendly text, the GitHub issue body /
clipboard report builders, the startup banner, the native-crash dump and the
``sys.excepthook`` / ``sys.unraisablehook`` installation.

The presentation lives in :mod:`src.gui.crash_ui`, which installs itself as the
**presenter** through :func:`set_presenter` at startup. Until that happens (a
CLI run, or an exception before the window exists) the handler degrades to
printing on stderr, so an error is never silently lost.

Two entry points are hooked at runtime:

* ``sys.excepthook`` — for exceptions that escape the interpreter (outside the
  Qt event loop).
* ``QApplication.notify`` — installed by the GUI presenter
  (:class:`src.gui.crash_ui.CrashHandlerApp`) for exceptions raised inside Qt
  event handlers / slots, which PySide6 otherwise lets die silently.
* ``threading.excepthook`` — for exceptions that escape a plain Python/worker
  thread. These MUST NOT build a dialog off the GUI thread: on macOS creating
  ``NSWindow`` (what a ``QWidget.show()/exec()`` does underneath) off the main
  thread raises ``NSInternalInconsistencyException`` and aborts the whole
  process. A crash reported from a worker thread is therefore logged in full
  (with the thread name) and its dialog is marshalled to the GUI thread by the
  presenter (``src.gui.crash_ui`` posts a ``_CrashEvent`` — ``postEvent`` is
  thread-safe); the app never restarts itself from a worker thread.

Not every exception that reaches those hooks is a crash: cancellation,
interpreter/thread teardown and Qt wrappers deleted during close are dropped
by :func:`_is_harmless_error` (logged for the record, never presented). The
handler exists to explain an actual crash, not to open a dialog for every
error.

Apply/reset failures are routed through the same presenter: the worker threads
report them via :class:`ApplyAlertMessage`, and the main window asks
:func:`show_error_dialog` (GUI module) to present them with the same
Copy/Report buttons.
"""

import logging
import os
import sys
import threading
import traceback
from typing import Callable, Optional
from urllib.parse import quote

# The native device engine is optional for *reporting*. A partial bundle (the
# 10.0 Windows beta shipped without the simpleidevice submodules) or a CLI-only
# install must still be able to classify and print an error: importing the
# class unconditionally raised ModuleNotFoundError at import time and killed the
# app before it could write a log or show the crash dialog.
try:
    from simpleidevice.exceptions import NotEnoughDiskSpaceError
except Exception:
    NotEnoughDiskSpaceError = None  # type: ignore[assignment]

from src.controllers.nugget_logger import get_log_path, get_log_tail
from src.exceptions.device_errors import is_connection_error, is_device_locked_error
from src.exceptions.nugget_exception import BackupDiskSpaceError
from src.utils.i18n import QT_TRANSLATE_NOOP

logger = logging.getLogger("GoldenNugget.crash")

#: Failures that deserve the "not enough disk space" text. The engine's class is
#: only part of the tuple when it actually imported.
_DISK_SPACE_ERRORS = (BackupDiskSpaceError,) + (
    (NotEnoughDiskSpaceError,) if isinstance(NotEnoughDiskSpaceError, type) else ()
)

ISSUES_URL = "https://github.com/GoldensHQ/GoldenNugget/issues/new"


# --------------------------------------------------------------------------- #
# Presenter hook (the GUI registers itself here)
# --------------------------------------------------------------------------- #

# ``presenter(summary, traceback_text, info, backup_path, on_restore)``.
# Kept as a module global so the GUI can plug in without this module importing
# Qt. ``None`` means "no user interface available" (CLI / very early startup).
_presenter: Optional[Callable[..., None]] = None


def set_presenter(presenter: Optional[Callable[..., None]]) -> None:
    """Install (or clear) the function that shows errors to the user."""
    global _presenter
    _presenter = presenter


def _app_name() -> str:
    return "GoldenNugget"


#: First-party packages that live in git submodules; when one is missing from
#: the checkout the crash report should say so instead of a bare ModuleNotFound.
_SUBMODULE_PACKAGES = ("awesomeui", "i18n")


def _missing_submodule(exc_value) -> Optional[str]:
    """Name the submodule missing from the checkout, else None."""
    name = getattr(exc_value, "name", "") or ""
    msg = ""
    try:
        msg = str(exc_value)
    except Exception:
        pass
    for package in _SUBMODULE_PACKAGES:
        if name == package or package in msg.split("'"):
            return package
    return None


def _format_error(exc_type, exc_value, exc_tb) -> str:
    """Return ``(short_summary, full_traceback)`` for the given exception."""
    try:
        summary = f"{exc_type.__name__}: {exc_value}"
    except Exception:
        summary = f"{exc_type.__name__}"
    tb = "".join(traceback.format_exception(exc_type, exc_value, exc_tb))
    if issubclass(exc_type, ModuleNotFoundError) and _missing_submodule(exc_value):
        tb = ("Hint: Did you forget to init submodules?\n"
              "(git submodule update --init)\n\n" + tb)
    return summary, tb


def _classify(exc_type, exc_value) -> dict:
    """Turn a caught exception into user-friendly metadata.

    Returns a dict with ``severity`` (Fatal/Serious/Moderate/Minor), ``fault``
    (approximate attribution) and ``friendly`` (a plain-language description).
    """
    try:
        name = getattr(exc_type, "__name__", "Error") or "Error"
    except Exception:
        name = "Error"
    msg = ""
    try:
        msg = str(exc_value)
    except Exception:
        pass
    try:
        module = getattr(exc_type, "__module__", "") or ""
    except Exception:
        module = ""

    # Defaults
    severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Serious"), QT_TRANSLATE_NOOP("Nugget", "Unknown"), f"An error occurred ({name})."

    # --- Device locked ---
    if is_device_locked_error(exc_value):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Moderate"), QT_TRANSLATE_NOOP("Nugget", "Your device"), \
            QT_TRANSLATE_NOOP("Nugget", "Your device is locked. Unlock it and keep it awake, then try again.")
    elif issubclass(exc_type, _DISK_SPACE_ERRORS):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Moderate"), QT_TRANSLATE_NOOP("Nugget", "Your computer's storage"), \
            (msg or QT_TRANSLATE_NOOP("Nugget", "The backup drive does not have enough free disk space. "
             "Free space or choose another backup location in Settings."))
    # --- File / OS / user-data issues (subclasses of OSError, so they MUST be
    # checked before the generic connection/OSError branch below). ---
    elif issubclass(exc_type, FileNotFoundError):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Minor"), QT_TRANSLATE_NOOP("Nugget", "Your files or setup"), \
            QT_TRANSLATE_NOOP("Nugget", "GoldenNugget couldn't find a file or folder it needed.")
    elif issubclass(exc_type, PermissionError):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Minor"), QT_TRANSLATE_NOOP("Nugget", "Your files or setup"), \
            QT_TRANSLATE_NOOP("Nugget", "GoldenNugget didn't have permission to access a file or folder.")
    elif issubclass(exc_type, FileExistsError):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Minor"), QT_TRANSLATE_NOOP("Nugget", "Your files or setup"), \
            QT_TRANSLATE_NOOP("Nugget", "GoldenNugget tried to create something that already exists.")
    elif issubclass(exc_type, (IsADirectoryError, NotADirectoryError)):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Minor"), QT_TRANSLATE_NOOP("Nugget", "Your files or setup"), \
            QT_TRANSLATE_NOOP("Nugget", "A file path was used as a folder (or a folder as a file).")
    # --- Device / connection ---
    elif is_connection_error(exc_value) or "terminated" in msg.lower():
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Moderate"), QT_TRANSLATE_NOOP("Nugget", "Your device or connection"), \
            QT_TRANSLATE_NOOP("Nugget", "GoldenNugget couldn't communicate with your device.")
    # --- Out of memory ---
    elif issubclass(exc_type, MemoryError):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Fatal"), QT_TRANSLATE_NOOP("Nugget", "Your computer"), \
            QT_TRANSLATE_NOOP("Nugget", "Your computer ran out of memory. Close some programs and try again.")
    # --- App logic / programming errors ---
    elif name == "NuggetException" or module.startswith("src."):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Serious"), QT_TRANSLATE_NOOP("Nugget", "The app (GoldenNugget)"), \
            QT_TRANSLATE_NOOP("Nugget", "GoldenNugget hit an internal problem.")
    # --- Missing git submodule (app components not checked out) ---
    elif (issubclass(exc_type, ModuleNotFoundError)
          and _missing_submodule(exc_value) is not None):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Serious"), QT_TRANSLATE_NOOP("Nugget", "Your installation"), \
            QT_TRANSLATE_NOOP("Nugget", "Did you forget to init submodules? Run: git submodule update --init")
    elif issubclass(exc_type, (TypeError, ValueError, KeyError, IndexError,
                               AttributeError, ImportError, NameError, OSError)):
        severity, fault, friendly = QT_TRANSLATE_NOOP("Nugget", "Serious"), QT_TRANSLATE_NOOP("Nugget", "The app (GoldenNugget)"), \
            QT_TRANSLATE_NOOP("Nugget", "GoldenNugget hit an internal problem.")

    info = {
        "severity": severity,
        "fault": fault,
        "friendly": friendly,
        "type_name": name,
    }
    detailed = getattr(exc_value, "detailed_text", None)
    if detailed:
        info["detailed_text"] = str(detailed)
    return info


def _log_tail_for_report() -> str:
    """Recent session log tail, bounded, with a header line."""
    try:
        tail = get_log_tail(64 * 1024).rstrip("\n")
        if not tail:
            return ""
        return f"\n\n--- Recent session log ({get_log_path()}) ---\n{tail}"
    except Exception:
        return ""


def _truncate(text: str, limit: int) -> str:
    if len(text) <= limit:
        return text
    head = text[: limit // 3]
    tail = text[- (2 * limit) // 3:]
    return f"{head}\n... [log truncated ...]\n{tail}"


def _diagnostics_text() -> str:
    """Environment details to make bug reports reproducible (Qt-free, best-effort)."""
    import platform

    lines = []
    try:
        from src.version import display_version
        lines.append(f"App: GoldenNugget {display_version()}")
    except Exception:
        pass
    lines.append(f"OS: {platform.platform()}")
    lines.append(f"Machine: {platform.machine()}")
    lines.append(f"Python: {sys.version.split()[0]} ({platform.python_implementation()})")
    frozen = getattr(sys, "frozen", False)
    lines.append(f"Runtime: {'PyInstaller' if frozen else 'source'} (frozen={frozen})")
    try:
        lines.append(f"Desktop: {_detect_desktop()}")
    except Exception:
        pass
    try:
        lines.append(f"Executable: {sys.executable}")
    except Exception:
        pass
    # Key libraries (import only if missing; never required).
    for pkg in ("simpleidevice",):
        try:
            mod = sys.modules.get(pkg) or __import__(pkg)
            lines.append(f"{pkg}: {getattr(mod, '__version__', 'unknown')}")
        except Exception:
            pass
    # Qt stack: report when present, skip in a Qt-free environment.
    for modname in ("PySide6", "shiboken6"):
        mod = sys.modules.get(modname)
        if mod is None:
            try:
                mod = __import__(modname)
            except Exception:
                mod = None
        if mod is not None:
            lines.append(f"{modname}: {getattr(mod, '__version__', 'unknown')}")
    qtcore = sys.modules.get("PySide6.QtCore")
    if qtcore is not None:
        try:
            lines.append(f"Qt: {qtcore.qVersion()}")
        except Exception:
            lines.append(f"Qt: {getattr(qtcore, '__version__', 'unknown')}")
    try:
        lines.append(f"Log file: {get_log_path()}")
    except Exception:
        pass
    return "\n".join(lines) or "unavailable"


def _build_issue_body(info: dict, summary: str, traceback_text: str,
                      include_log: bool = True) -> str:
    """Assemble the text pasted into the prefilled GitHub issue."""
    try:
        from src.version import display_version
        version = display_version()
    except Exception:
        version = "unknown"
    body = (
        "## GoldenNugget Error Report\n\n"
        f"**App version:** {version}\n"
        f"**Severity:** {info.get('severity', 'Unknown')}\n"
        f"**Likely cause:** {info.get('fault', 'Unknown')}\n"
    )
    thread = info.get("thread")
    if thread:
        body += f"**Thread:** {thread}\n"
    try:
        body += f"**Log:** `{get_log_path()}`\n"
    except Exception:
        pass
    body += (
        f"\n**What went wrong:**\n{info.get('friendly', 'An error occurred.')}\n\n"
        f"**Error:** `{summary}`\n\n"
    )
    detailed = info.get("detailed_text")
    if detailed:
        body += f"**Details:** {detailed}\n\n"
    body += (
        "<details><summary>Environment</summary>\n\n"
        "```\n" + _truncate(_diagnostics_text(), 8 * 1024) + "\n```\n\n"
        "</details>\n\n"
        "<details><summary>Technical details</summary>\n\n"
        "```\n" + _truncate(traceback_text, 16 * 1024) + "\n```\n\n"
        "</details>\n\n"
    )
    if include_log:
        log_tail = _log_tail_for_report()
        if log_tail:
            body += ("<details><summary>Session log</summary>\n\n"
                     "```\n" + _truncate(log_tail, 24 * 1024) +
                     "\n```\n\n</details>\n\n")
    body += "<!-- Please add any steps you took before this error appeared. -->"
    return body


def _build_issues_url(info: dict, summary: str, traceback_text: str) -> str:
    title = f"Error: {info['severity']} - {info['friendly']}"
    body = _build_issue_body(info, summary, traceback_text, include_log=True)
    return f"{ISSUES_URL}?title={quote(title)}&body={quote(body)}"


def _full_report(info: dict, summary: str, traceback_text: str) -> str:
    """The complete clipboard payload: report + traceback + session log."""
    report = _build_issue_body(info, summary, traceback_text, include_log=True)
    return report.replace("<!-- Please add any steps you took before this error appeared. -->",
                          "").rstrip()


def _restart_app():
    """Relaunch GoldenNugget from the crash handler so the session keeps
    working after an unexpected error. Uses the same args the process was
    started with.

    Main-thread only — the restart replaces the process and running it from a
    worker thread is undefined; :func:`_handle_crash` never calls this after a
    worker-thread crash.
    """
    from src.utils.restart import restart_app
    restart_app()


def _show_crash_dialog(summary: str, traceback_text: str, exc_type=None, exc_value=None):
    """Hand a crash to the GUI presenter, or print it when there is none.

    Returns True only when the user asked to restart the app (the GUI
    presenter's CrashDialog reports the choice; None/False elsewhere).
    """
    info = _classify(exc_type, exc_value) if exc_type is not None else None
    if info is not None:
        info["thread"] = threading.current_thread().name
    if _presenter is None:
        # No user interface yet — fall back to printing so nothing is lost.
        print(f"CRASH: {summary}\n{traceback_text}", file=sys.stderr)
        return False
    return _presenter(summary, traceback_text, info) is True


def _on_main_thread() -> bool:
    """Qt-free stand-in for ``src.gui.crash_ui._on_gui_thread``.

    The GUI thread IS the main thread here (``QApplication`` is created on
    it), so "may we restart the process" can be answered without importing
    Qt. The authoritative widget-affinity check lives in the GUI presenter.
    """
    return threading.current_thread() is threading.main_thread()


def _handle_crash(exc_type, exc_value, exc_tb):
    if _is_harmless_error(exc_type, exc_value, exc_tb):
        # Shutdown races, cancellation and deleted Qt wrappers reach the same
        # hooks as a real crash. Keep a line in the log for diagnosis, but do
        # not present them: a modal "Detected an Error" dialog during close is
        # worse than the error itself.
        logger.debug("Ignored harmless exception (thread=%s): %s: %s",
                     threading.current_thread().name,
                     getattr(exc_type, "__name__", "Error"), exc_value)
        return
    summary, tb = _format_error(exc_type, exc_value, exc_tb)
    if exc_type is not KeyboardInterrupt:
        logger.error("Uncaught exception (thread=%s): %s\n%s",
                     threading.current_thread().name, summary, tb)
    if not _on_main_thread():
        # A worker thread crashed. NEVER restart the process here (os.execv is
        # main-thread only) and never let a widget be built: the presenter
        # (src.gui.crash_ui) posts its dialog to the GUI thread instead. This
        # thread keeps running — the session is not lost.
        _show_crash_dialog(summary, tb, exc_type, exc_value)
        return
    try:
        wants_restart = _show_crash_dialog(summary, tb, exc_type, exc_value)
    except Exception:
        # Never let the crash handler itself crash the app. Do NOT restart:
        # a crash before the window exists would loop dialog -> execv forever.
        # Returning lets the interpreter exit normally; the user relaunches.
        print(f"CRASH: {summary}\n{tb}", file=sys.stderr)
        return
    if wants_restart:
        _restart_app()
    # Anything else: the dialog is dismissed and the uncaught exception lets
    # the process exit normally (excepthook) or the event loop keeps running
    # (notify-guard path) — a startup crash can no longer loop forever.


def _excepthook(exc_type, exc_value, exc_tb):
    # Only swallow ordinary exceptions; KeyboardInterrupt should still exit.
    if issubclass(exc_type, KeyboardInterrupt):
        sys.__excepthook__(exc_type, exc_value, exc_tb)
        return
    _handle_crash(exc_type, exc_value, exc_tb)


def _is_dead_object_event(exc_value, exc_tb) -> bool:
    """True when Qt delivered an event to an object whose Python wrapper is
    already gone, usually while windows are torn down on close. PySide raises
    while converting that object for a Python event filter, before any of our
    code runs, so the traceback has no frame past ``notify``. Nothing can
    handle such an event; errors raised inside our own handlers have deeper
    frames and still reach the crash dialog."""
    try:
        message = str(exc_value)
    except Exception:
        return False
    return (("already deleted" in message or "has been deleted" in message)
            and exc_tb is not None and exc_tb.tb_next is None)


#: Message fragments that identify teardown noise rather than a crash. A
#: thread pool that was shut down while a worker still scheduled on it, or an
#: event loop closed under a pending callback, is a state the app is already
#: leaving -- it is not a reason to open a modal error report.
_HARMLESS_MESSAGE_FRAGMENTS = (
    "cannot schedule new futures after shutdown",
    "cannot schedule new futures after interpreter shutdown",
    "event loop is closed",
    "coroutine ignored generatorexit",
)


def _is_harmless_error(exc_type, exc_value, exc_tb=None) -> bool:
    """True for exceptions that mean "we are shutting down", not "we crashed".

    Cancellation and interpreter/thread teardown raise exceptions that arrive
    through the same hooks as a real crash (``threading.excepthook``,
    ``QApplication.notify``); presenting them turned an ordinary close into a
    modal error dialog. They are still logged, just never reported.
    """
    if exc_type is None:
        return False
    try:
        if issubclass(exc_type, (KeyboardInterrupt, SystemExit, GeneratorExit)):
            return True
        import asyncio
        import concurrent.futures
        if issubclass(exc_type, (asyncio.CancelledError,
                                 concurrent.futures.CancelledError)):
            return True
        if issubclass(exc_type, BrokenPipeError):
            return True
    except Exception:
        pass
    if _is_dead_object_event(exc_value, exc_tb):
        return True
    try:
        message = str(exc_value).lower()
    except Exception:
        message = ""
    return any(fragment in message for fragment in _HARMLESS_MESSAGE_FRAGMENTS)


def _detect_desktop() -> str:
    """Detect the current desktop environment."""
    if sys.platform == "linux":
        de = (os.environ.get("XDG_CURRENT_DESKTOP")
              or os.environ.get("XDG_SESSION_DESKTOP")
              or os.environ.get("DESKTOP_SESSION")
              or "unknown")
        session_type = os.environ.get("XDG_SESSION_TYPE") or "unknown"
        return f"{de} ({session_type})"
    elif sys.platform == "darwin":
        return "AppKit"
    elif sys.platform == "win32":
        return "Win32"
    else:
        return sys.platform


def print_startup_banner() -> None:
    """Print a startup info banner to the terminal."""
    try:
        from src.version import App_Build, App_Version
        version_str = str(App_Version)
        beta_build = int(App_Build)
    except Exception:
        version_str = "unknown"
        beta_build = 0

    if beta_build > 0:
        version_str += f" (beta {beta_build})"

    frozen = getattr(sys, "frozen", False)
    run_env = "PyInstaller" if frozen else "generic"

    desktop = _detect_desktop()

    is_release = "yes" if (frozen and beta_build == 0) else "no"
    is_beta = "yes" if beta_build > 0 else "no"

    # Only reliable in the official GitHub Actions workspace;
    # always "yes" locally or on other repos.
    off_build = "no" if os.environ.get("GITHUB_ACTIONS") else "yes"

    print(f"GoldenNugget {version_str}")
    print(f"Running on: {sys.platform} ({run_env})")
    print(f"Desktop: {desktop}")
    print(f"IsRelease?: {is_release}")
    print(f"IsBeta?: {is_beta}")
    print(f"Off-Build?: {off_build}")


def _install_faulthandler():
    """Route native crashes (segfault / stack overflow / fatal abort) to a
    dedicated dump file. Python exceptions are handled by the crash dialog, but
    a native fault kills the process before the interpreter can react - this
    captures whatever stack is left so the bug can be diagnosed."""
    try:
        import faulthandler

        from src.controllers.nugget_logger import get_log_dir
        dump_path = os.path.join(get_log_dir(), "nugget_crash_backtrace.log")
        dump_file = open(dump_path, "ab", buffering=0)
        faulthandler.enable(all_threads=True, file=dump_file)
        print(f"[init] Native-crash backtraces -> {dump_path}", file=sys.stderr)
    except Exception:
        pass


def install_crash_handler():
    """Install the global uncaught-exception handler (Qt-free part).

    Call once before the window is created. Errors are printed until a GUI
    presenter is registered through :func:`set_presenter`. Native crashes
    (which never raise a Python exception) are captured into a dedicated
    backtrace dump instead.
    """
    print_startup_banner()
    _install_faulthandler()
    sys.excepthook = _excepthook
    # Plain Python threads (queue workers, asyncio.ToThread helpers, ...)
    # route uncaught exceptions through threading.excepthook, which by default
    # only prints. Route them into the same handler so the report reaches the
    # log AND a dialog can be shown — on the GUI thread via _handle_crash's
    # worker-thread path (never building widgets off the main thread).
    try:
        def _threading_excepthook(args):
            if issubclass(args.exc_type, KeyboardInterrupt):
                traceback.print_exception(args.exc_type, args.exc_value, args.exc_traceback)
                return
            _handle_crash(args.exc_type, args.exc_value, args.exc_traceback)
        threading.excepthook = _threading_excepthook
    except Exception:
        pass
    # Sys.unraisablehook catches errors in __del__ / finalizers, which would
    # otherwise be reported to stderr and might quietly abort cleanup.
    try:
        import warnings

        def _unraisable(unraisable):
            summary = f"{unraisable.exc_type.__name__}: {unraisable.exc_value}"
            warnings.warn(
                f"Unraisable exception in GoldenNugget: {summary}",
                RuntimeWarning,
                stacklevel=2,
            )

        sys.unraisablehook = _unraisable
    except Exception:
        pass
