"""Lightweight FileToRestore definition, kept outside src.restore.

Importing anything under the src.restore package executes its __init__.py,
which pulls in pymobiledevice3. Tweak modules only need this class at import
time, so it lives here (light stdlib-only namespace package) to keep the
tweak -> restore import chain free of the device stack.
"""
from enum import IntFlag
from os import PathLike


class _FileMode(IntFlag):
    S_IFDIR  = 0o0040000
    S_IFREG  = 0o0100000

    S_IRUSR  = 0o0000400
    S_IWUSR  = 0o0000200
    S_IXUSR  = 0o0000100

    S_IRGRP  = 0o0000040
    S_IXGRP  = 0o0000010

    S_IROTH  = 0o0000004
    S_IXOTH  = 0o0000001


class FileToRestore:
    def __init__(self,
                 contents: bytes | str | None, restore_path: str, contents_path: str | PathLike[str] | None = None, domain: str | None = "",
                 owner: int = 501, group: int = 501, mode: _FileMode = None
                ):
        self.contents = contents
        self.contents_path = contents_path
        self.restore_path = restore_path
        self.domain = domain
        self.owner = owner
        self.group = group
        self.mode = mode
