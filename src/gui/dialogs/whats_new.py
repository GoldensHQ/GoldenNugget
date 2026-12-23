"""What's New window shown after the app was updated to a new version.

The last version the user saw is stored in the settings store under
``whats_new/last_version``; the window appears whenever the running version
is newer. A fresh install (no stored version) starts silent — the user has
nothing to catch up on.

The window content comes from the release's section in the bundled
``NEWS.md`` (single source of truth with the shipped changelog). Without it
the short :data:`WHATS_NEW` bullets are shown.

Release media: drop images/GIFs named ``<version>-*.png|.jpg|.gif|...`` into
``src/gui/whats_new/`` (see the README there); they ship with every packaged
version and are shown under the bullets, GIFs animating.
"""


from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    QSize,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QGuiApplication, QImageReader

from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme
from src.utils.i18n import QT_TRANSLATE_NOOP

# Short fallback bullets when NEWS.md is unavailable.
WHATS_NEW = {
    "10.0": [
        QT_TRANSLATE_NOOP("WhatsNew", "iOS 27 support is no longer experimental, and applies no longer reboot into a mid-apply wipe."),
        QT_TRANSLATE_NOOP("WhatsNew", "Faster repeat applies with the fast backup cache (experimental)."),
        QT_TRANSLATE_NOOP("WhatsNew", "Safer applies: the backup is verified before the device is touched."),
        QT_TRANSLATE_NOOP("WhatsNew", "Mobile Helper: sign in with your Apple ID to sign and sideload IPAs."),
        QT_TRANSLATE_NOOP("WhatsNew", "New dark look with 8 accent colors, loading screens and the gold dock shimmer."),
        QT_TRANSLATE_NOOP("WhatsNew", "Fixed the empty-window crash on Windows and dead releases on older Linux distros."),
    ],
}

_GENERIC = [
    QT_TRANSLATE_NOOP("WhatsNew", "Bug fixes and improvements."),
]

_MEDIA_DIR = Path(__file__).resolve().parents[1] / "whats_new"
_MEDIA_EXTS = {".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg"}


def _version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split(".") if part.isdigit())


def _news_path() -> Path:
    """The bundled NEWS.md: PyInstaller bundle root in a frozen app."""
    meipass = getattr(sys, "_MEIPASS", None)
    if meipass:
        return Path(meipass) / "NEWS.md"
    return Path(__file__).resolve().parents[3] / "NEWS.md"


def _plain(markdown: str) -> str:
    """Markdown emphasis/backticks stripped for the plain-text labels."""
    return markdown.replace("**", "").replace("`", "")


def _release_blocks(version: str) -> list[tuple[str, str]]:
    """The ``## <version>`` section of NEWS.md as ``(kind, text)`` blocks.

    kind: ``head`` (### section), ``bullet`` (list item) or ``text`` (any
    other non-empty line). Empty when the file or section is missing — the
    caller falls back to the short :data:`WHATS_NEW` bullets.
    """
    try:
        lines = _news_path().read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    for index, line in enumerate(lines):
        if line.strip() == f"## {version}":
            start = index + 1
            break
    else:
        return []
    blocks: list[tuple[str, str]] = []
    for line in lines[start:]:
        stripped = line.strip()
        if stripped.startswith("## "):  # the next release's section
            break
        if line.startswith((" ", "\t")) and blocks:
            # A wrapped continuation of the previous bullet/paragraph.
            kind, text = blocks[-1]
            blocks[-1] = (kind, f"{text} {stripped}")
        elif stripped.startswith("### "):
            blocks.append(("head", _plain(stripped[4:])))
        elif stripped.startswith("- "):
            blocks.append(("bullet", _plain(stripped[2:])))
        elif stripped.startswith("#"):  # the file title, not a section
            continue
        else:
            blocks.append(("text", _plain(stripped)))
    return blocks


def _media_files(version: str) -> list[Path]:
    """Every bundled image/GIF for one version, in file-name order."""
    if not _MEDIA_DIR.is_dir():
        return []
    return sorted(
        path for path in _MEDIA_DIR.iterdir()
        if path.name.startswith(version + "-")
        and path.suffix.lower() in _MEDIA_EXTS)


def _scaled_size(max_w: int, max_h: int, width: int, height: int) -> QSize:
    """Display size within the card, aspect kept."""
    if width <= 0 or height <= 0:
        return QSize(max_w, max_h // 2)  # unknown intrinsic size (a broken GIF)
    scale = min(1.0, max_w / width, max_h / height)
    return QSize(round(width * scale), round(height * scale))


class _WhatsNewController(QObject):
    changed = Signal()

    def __init__(self, dialog, version, blocks, media, max_w, max_h,
                 parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._heading = QCoreApplication.translate(
            "WhatsNew", "What's New in GoldenNugget {0}").format(version)
        self._blocks = [
            {
                "text": ("•  " + text) if kind == "bullet" else text,
                "head": kind == "head",
            }
            for kind, text in blocks
        ]
        self._media = []
        for path in media:
            reader = QImageReader(str(path))
            if not reader.canRead():  # unreadable/broken asset: skip it silently
                continue
            size = _scaled_size(
                max_w, max_h, reader.size().width(), reader.size().height())
            self._media.append({
                "source": QUrl.fromLocalFile(str(path)).toString(),
                "animated": path.suffix.lower() == ".gif",
                "width": size.width(),
                "height": size.height(),
            })
        self._continue_label = QCoreApplication.translate("WhatsNew", "Continue")

    @Property(str, notify=changed)
    def heading(self):
        return self._heading

    @Property("QVariantList", notify=changed)
    def blocks(self):
        return [dict(item) for item in self._blocks]

    @Property("QVariantList", notify=changed)
    def media(self):
        return [dict(item) for item in self._media]

    @Property(str, notify=changed)
    def continueLabel(self):
        return self._continue_label

    @Slot()
    def accept(self):
        self._dialog.accept()


class WhatsNewDialog(QmlWindow):
    """ConfirmationDialog's look, plus a media strip under the bullets."""

    def __init__(self, parent, version: str,
                 blocks: list[tuple[str, str]], media: list[Path]):
        # Same size as the main window (main_app.py's resize rule for
        # MainWindow: 1000x600 minimum, 1100x760 cap, 80px screen margin).
        screen = QGuiApplication.primaryScreen()
        avail = screen.availableGeometry() if screen else None
        width = max(1000, min(1100, (avail.width() if avail else 1180) - 80))
        height = max(600, min(760, (avail.height() if avail else 840) - 80))
        title = QCoreApplication.translate(
            "WhatsNew", "What's New in GoldenNugget {0}").format(version)
        self._controller = _WhatsNewController(
            self, version, blocks, media,
            max(1, width - 80), max(1, height * 45 // 100))
        super().__init__(
            "whats_new_dialog.qml",
            {"whatsNewController": self._controller},
            parent=parent,
            title=title,
            modal=True,
            size=(width, height),
            clear_color="bg_primary",
        )
        self.setMinimumWidth(460)
        self._retheme()
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()


def show_whats_new(parent=None, version: str | None = None) -> None:
    from src.version import App_Version

    version = version or App_Version
    blocks = _release_blocks(version)
    if not blocks:
        bullets = WHATS_NEW.get(version, _GENERIC)
        blocks = [("bullet", QCoreApplication.translate("WhatsNew", bullet))
                  for bullet in bullets]
    dialog = WhatsNewDialog(parent, version, blocks, _media_files(version))
    dialog.exec()
    dialog.deleteLater()


def maybe_show_whats_new(parent, settings, version: str | None = None) -> bool:
    """Show the window once per new version; returns True when shown."""
    from src.version import App_Version

    version = version or App_Version
    last = settings.value("whats_new/last_version", "", type=str)
    if last and _version_key(version) <= _version_key(last):
        return False
    if last:  # fresh installs start silent; only an update opens the window
        show_whats_new(parent, version)
    settings.setValue("whats_new/last_version", version)
    return bool(last)
