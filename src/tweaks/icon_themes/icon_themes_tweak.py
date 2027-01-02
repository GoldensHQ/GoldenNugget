"""
icon themes tweak.
It's there because app icons are never touched: a WebClip folder per themed app points at the
real bundle id and carries the icon png, delivered as normal HomeDomain files.
"""
import os, plistlib, shutil, tempfile, zipfile
from collections import OrderedDict
from shutil import copyfile

from src.utils.file_to_restore import FileToRestore
from src.utils.i18n import QCoreApplication
from src.utils.paths import app_data_dir

from ..preference_validation import valid_bundle_identifier
from ..tweak_classes import Tweak
from .icon_theme import IconTheme


def persistent_themes_dir() -> str:
    # stable folder so applies/presets never depend on the original picker location
    folder = os.path.join(str(app_data_dir()), "IconThemes")
    os.makedirs(folder, exist_ok=True)
    return folder


def make_webclip_plist(bundle_id: str, display_name: str) -> bytes:
    info = {
        "ApplicationBundleIdentifier": bundle_id, "ApplicationBundleVersion": 1,
        "ClassicMode": False, "ConfigurationIsManaged": False,
        "ContentMode": "UIWebClipContentModeRecommended", "FullScreen": True,
        "IconIsPrecomposed": False, "IconIsScreenShotBased": False, "IgnoreManifestScope": False,
        "IsAppClip": False, "Orientations": 0, "ScenelessBackgroundLaunch": False,
        "Title": display_name, "WebClipStatusBarStyle": "UIWebClipStatusBarStyleDefault",
        "RemovalDisallowed": False,
    }
    return plistlib.dumps(info, fmt=plistlib.PlistFormat.FMT_XML)


class IconThemesTweak(Tweak):
    def __init__(self):
        super().__init__(key=None)
        self.themes: list[IconTheme] = []
        self.reset_webclip_folders: list[str] = []

    def is_empty(self) -> bool:
        return not self._theme_index

    @property
    def themes(self):  # pyright: ignore[reportRedeclaration]
        return list(self._theme_index.values())

    @themes.setter
    def themes(self, themes):  # pyright: ignore[reportRedeclaration]
        self._theme_index = OrderedDict((theme.bundle_id, theme) for theme in themes)

    def add_theme(self, theme: IconTheme):
        self._theme_index.pop(theme.bundle_id, None)
        self._theme_index[theme.bundle_id] = theme

    def remove_theme(self, bundle_id: str):
        self._theme_index.pop(bundle_id, None)

    @staticmethod
    def strip_icon_suffix(filename: str) -> str:
        base = os.path.splitext(filename)[0]
        for suffix in ("-large", "@2x", "@3x"):
            if base.endswith(suffix):
                return base[:-len(suffix)]
        return base

    @staticmethod
    def _dpi_rank(rel_path: str) -> int:
        # flat files win, then @3x, then @2x folders
        parts = rel_path.replace("\\", "/").split("/")
        if len(parts) == 1:
            return 0
        parent = parts[-2].lower()
        if "3x" in parent:
            return 1
        if "2x" in parent:
            return 2
        return 3

    @classmethod
    def scan_icon_pack(cls, folder: str) -> list[tuple[str, str]]:
        IMAGE_EXTENSIONS = (".png", ".heic", ".jpg", ".jpeg", ".webp")
        best: dict[str, tuple[int, int, str]] = {}
        for root, dirs, files in os.walk(folder):
            dirs[:] = [d for d in dirs if not d.startswith((".", "_", "__MACOSX"))]
            for name in sorted(files):
                if name.startswith(".") or not name.lower().endswith(IMAGE_EXTENSIONS):
                    continue
                path = os.path.join(root, name)
                if not os.path.isfile(path):
                    continue
                bundle_id = cls.strip_icon_suffix(name)
                if not bundle_id:
                    continue
                rel = os.path.relpath(path, folder)
                rank = (cls._dpi_rank(rel), len(rel), path)
                prev = best.get(bundle_id)
                if prev is None or rank < prev:
                    best[bundle_id] = rank
        return sorted((bid, path) for bid, (_, _, path) in best.items())

    def import_pack(self, folder: str) -> tuple[int, list[str]]:
        added, skipped = 0, []
        for bundle_id, path in self.scan_icon_pack(folder):
            theme = IconTheme(bundle_id=bundle_id, icon_path=path)
            if not self.store_icon(theme):
                skipped.append(bundle_id)
                continue
            self.add_theme(theme)
            added += 1
        return added, skipped

    def import_pack_zip(self, archive_path: str, theme_name: str = None) -> tuple[int, list[str]]:
        tmp = tempfile.mkdtemp(prefix="icontheme_pack_")
        try:
            with zipfile.ZipFile(archive_path) as zf:
                from src.controllers.archive_safety import checked_members
                checked_members(zf)
                zf.extractall(tmp)
            return self.import_pack(self.resolve_icon_folder(tmp, theme_name))
        except (zipfile.BadZipFile, OSError):
            return 0, []
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    @staticmethod
    def resolve_icon_folder(extract_root: str, theme_name: str = None) -> str:
        if theme_name:
            named = os.path.join(extract_root, theme_name)
            if os.path.isdir(named):
                return named
        best, best_len = extract_root, float("inf")
        for root, dirs, files in os.walk(extract_root):
            if os.path.basename(root) == "IconBundles":
                return root
            n = len(files)
            if n and n < best_len:
                best, best_len = root, n
        return best

    def store_icon(self, theme: IconTheme):
        safe = "".join(c if c.isalnum() or c in "._-" else "_" for c in theme.bundle_id)
        dest = os.path.join(persistent_themes_dir(), f"{safe}.png")
        try:
            if theme.icon_data is not None:
                with open(dest, "wb") as f:
                    f.write(theme.icon_data)
                theme.icon_path, theme.icon_data = dest, None
                return True
            if theme.icon_path and os.path.isfile(theme.icon_path):
                if os.path.realpath(theme.icon_path) != os.path.realpath(dest):
                    copyfile(theme.icon_path, dest)
                theme.icon_path = dest
                return True
        except OSError:
            pass
        return False

    def sanitize_display_name(self, name: str) -> str:
        # commas break the folder name pattern, path separators break restore paths
        return "".join(" " if c in ",/" else c for c in name)

    def apply_tweak(self, files_to_restore: list[FileToRestore], output_dir: str = None,
                    update_label=lambda x: None):
        if self.is_empty() and not self.reset_webclip_folders:
            return
        if self.reset_webclip_folders:
            update_label(QCoreApplication.tr("Resetting icon themes..."))
            for folder in self.reset_webclip_folders:
                files_to_restore.append(FileToRestore(contents=b"", restore_path=folder, domain="HomeDomain"))
            self.reset_webclip_folders = []
            files_to_restore.append(FileToRestore(contents=b"", restore_path="Library/WebClips/note", domain="HomeDomain"))
            update_label(QCoreApplication.tr("Adding icon themes..."))
            return
        update_label(QCoreApplication.tr("Generating icon themes..."))
        skipped = []
        for theme in self.themes:
            # bundle_id can come from a preset json and lands in a restore path
            if not valid_bundle_identifier(theme.bundle_id):
                skipped.append(theme.bundle_id)
                continue
            display_name = self.sanitize_display_name(theme.display_name)
            folder = f"Library/WebClips/Cowabunga_{theme.bundle_id},{display_name}.webclip"
            files_to_restore.append(FileToRestore(
                contents=make_webclip_plist(theme.bundle_id, display_name),
                restore_path=f"{folder}/Info.plist", domain="HomeDomain"))
            data = theme.get_icon_data()
            if data is None and theme.icon_path and os.path.isfile(theme.icon_path):
                with open(theme.icon_path, "rb") as f:
                    data = f.read()
            if data is None:
                skipped.append(theme.bundle_id)
                continue
            files_to_restore.append(FileToRestore(
                contents=data, restore_path=f"{folder}/icon.png", domain="HomeDomain"))
        themed_ids = [t.bundle_id for t in self.themes if valid_bundle_identifier(t.bundle_id)]
        if themed_ids:
            files_to_restore.append(FileToRestore(
                contents=("\n".join(themed_ids) + "\n").encode(),
                restore_path="Library/WebClips/note", domain="HomeDomain"))
        if skipped:
            update_label(QCoreApplication.tr("Skipped icon themes without icon file: {0}").format(", ".join(skipped)))
        update_label(QCoreApplication.tr("Adding icon themes..."))
