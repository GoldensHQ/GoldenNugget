"""Compatibility shim for the compiled Qt resource bundle.

The artwork used to ship as a 28 MB generated Python module (609k lines of
byte literals) that the interpreter compiled and parsed on every launch. It is
a binary ``resources.rcc`` now — see :mod:`src.qt.resources`.

This module is kept so ``from src.qt import resources_rc`` (still used by the
awesomeUI submodule and by older checkouts) registers the artwork as an import
side effect.
"""
from src.qt.resources import ensure_resources

ensure_resources()
