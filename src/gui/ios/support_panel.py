"""Developers / contributors panel and the home community links.

The layout lives in ``src/gui/qml/support_panel.qml`` and
``src/gui/qml/community_links.qml``; this module keeps the models (credits,
translation contributors) and the asynchronous avatar fetches.
"""

import hashlib
import os
import weakref
from urllib.parse import urlparse

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    QRectF,
    QSize,
    Qt,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtGui import QDesktopServices, QImage, QPainter, QPainterPath
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtWidgets import QSizePolicy
from shiboken6 import isValid

from src.gui.credits import (
    CREDIT_AVATAR_SOURCES,
    CREDIT_AVATARS,
    CREDITS,
    TELEGRAM_LABEL,
    TELEGRAM_URL,
)
from src.gui.ios.contributor_media import (
    TRANSLATIONS_REPOSITORY,
    ContributorMedia,
    github_owner,
)
from src.gui.qml_support import QmlPage


def _tr(text):
    return QCoreApplication.translate("SupportPanel", text)


def _qml_source(path):
    """A QML-friendly URL for a qrc resource or a local file path."""
    if not path:
        return ""
    if path.startswith(':/'):
        return 'qrc' + path
    if os.path.isabs(path):
        return QUrl.fromLocalFile(path).toString()
    return path


def _circular(image: QImage, extent: int = 0) -> QImage:
    """Center-crop *image* to a square and mask it to an antialiased circle.

    ``SupportAvatar`` draws the avatar inside a rounded ``Rectangle``, but
    ``clip`` clips to the bounding rectangle, not the rounded shape, so a
    portrait showed its square corners. The widgets version masked portraits
    with a ``QPainterPath`` ellipse; this is the same mask applied to the
    QML-delivered image, which also keeps the corners transparent over any
    card background (glass included).
    """
    if image.isNull():
        return image
    side = min(image.width(), image.height())
    square = image.copy((image.width() - side) // 2,
                        (image.height() - side) // 2, side, side)
    target = max(1, int(extent)) if extent and extent > 0 else side
    if target != side:
        square = square.scaled(
            target, target,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation)
    result = QImage(square.size(), QImage.Format.Format_ARGB32_Premultiplied)
    result.fill(Qt.GlobalColor.transparent)
    painter = QPainter(result)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing)
    mask = QPainterPath()
    mask.addEllipse(QRectF(result.rect()))
    painter.setClipPath(mask)
    painter.drawImage(0, 0, square)
    painter.end()
    return result


class _SupportAvatarProvider(QQuickImageProvider):
    """``image://supportavatar/<key>`` serves the round contributor avatars.

    Both the portraits bundled with the app and the ones downloaded at
    runtime go through here, so every avatar is masked by the same ellipse.
    """

    def __init__(self):
        # Keep provider images synchronous (see ThemedIconProvider): an
        # asynchronous load runs requestImage on the QQuickPixmapReader thread
        # and can deadlock against the GUI thread's GIL.
        super().__init__(QQuickImageProvider.Image)
        self._images = {}

    def add(self, data) -> str:
        digest = hashlib.sha1(bytes(data)).hexdigest()[:12]
        self._images[digest] = bytes(data)
        return f"image://supportavatar/{digest}"

    def add_image(self, image: QImage) -> str:
        image = QImage(image)
        digest = hashlib.sha1(bytes(image.constBits())).hexdigest()[:12]
        self._images[digest] = image
        return f"image://supportavatar/{digest}"

    def requestImage(self, image_id, size, requested_size=None):
        value = self._images.get(str(image_id))
        if isinstance(value, (bytes, bytearray)):
            image = QImage.fromData(value)
        elif isinstance(value, QImage):
            image = value
        else:
            image = QImage()
        extent = 0
        if isinstance(requested_size, QSize) and requested_size.width() > 0:
            extent = requested_size.width()
        image = _circular(image, extent)
        if isinstance(size, QSize):
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


def _entry(name, role, url, portrait="", remote=None, icon="", icon_color="",
           posterboard=False, avatar_provider=None):
    source = ""
    if portrait:
        image = QImage(portrait)
        if avatar_provider is not None and not image.isNull():
            source = avatar_provider.add_image(image)
        else:
            source = _qml_source(portrait)
    return {
        "name": name,
        "role": _tr(role),
        "url": url,
        "avatarKind": "image" if portrait else "icon" if icon else "letter",
        "avatarSource": source,
        "iconPath": icon,
        "iconColor": icon_color,
        "initial": name[:1].upper(),
        "posterboard": posterboard,
        "remote": remote,
    }


def _remote_avatar_url(link):
    """The avatar URL ``ContributorMedia.avatar`` would fetch for ``link``."""
    owner = github_owner(link)
    direct = (urlparse(link).scheme == 'https'
              and urlparse(link).hostname == 'cdn.discordapp.com')
    if not owner and not direct:
        return None
    return link if direct else f'https://github.com/{owner}.png?size=176'


class _SupportController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._provider = _SupportAvatarProvider()
        self._title = _tr('Developers')
        self._credits_heading = _tr('Contributors & Acknowledgments')
        self._translations_heading = _tr('Translations')
        self._translation_status = _tr('Loading translation contributors…')
        self._translation_status_visible = True
        self._translations_started = False
        self._translations = []
        self._team = []
        portraits = (
            ":/credits/awesomenull.png",
            ":/credits/windows11aero.png",
            ":/credits/kik4311.png",
            CREDIT_AVATARS.get("https://discord.com/users/1155026301791514655", ""),
        )
        for (role, name, url), portrait in zip(CREDITS[:len(portraits)], portraits):
            self._team.append(_entry(name, role, url, portrait=portrait or "",
                                     remote=url,
                                     avatar_provider=self._provider))
        acknowledgements = [credit for credit in CREDITS[len(portraits):]
                            if credit[0] not in ('Translations', 'Legacy Translations')]
        self._credits = []
        for role, name, url in acknowledgements:
            if role == 'PosterBoard Help':
                from pathlib import Path
                image = (Path(__file__).resolve().parents[2]
                         / 'qt' / 'credits' / 'posterboard-help.png')
                entry = _entry(name, role, url, portrait=str(image),
                               posterboard=True,
                               avatar_provider=self._provider)
            else:
                entry = _entry(
                    name, role, url,
                    portrait=CREDIT_AVATARS.get(url, ""),
                    remote=CREDIT_AVATAR_SOURCES.get(url, url),
                    icon=(':/icon/discord.svg'
                          if url.startswith(('https://discord.gg/',
                                             'https://discord.com/invite/'))
                          else ''),
                    icon_color='#5865F2',
                    avatar_provider=self._provider,
                )
            self._credits.append(entry)

    # ---------- properties ----------

    @Property(str, notify=changed)
    def title(self):
        return self._title

    def set_title(self, text: str) -> None:
        self._title = text or ""
        self.changed.emit()

    @Property(str, notify=changed)
    def creditsHeading(self):
        return self._credits_heading

    @Property(str, notify=changed)
    def translationsHeading(self):
        return self._translations_heading

    @Property(str, notify=changed)
    def translationStatus(self):
        return self._translation_status

    @Property(bool, notify=changed)
    def translationStatusVisible(self):
        return self._translation_status_visible

    @Property("QVariantList", notify=changed)
    def team(self):
        return [dict(item) for item in self._team]

    @Property("QVariantList", notify=changed)
    def creditRows(self):
        return [dict(item) for item in self._credits]

    @Property("QVariantList", notify=changed)
    def translations(self):
        return [dict(item) for item in self._translations]

    # ---------- actions ----------

    @Slot(str)
    def openUrl(self, url) -> None:
        if url:
            QDesktopServices.openUrl(QUrl(url))

    @Slot()
    def openTranslations(self) -> None:
        QDesktopServices.openUrl(QUrl(
            f'https://github.com/{TRANSLATIONS_REPOSITORY}/graphs/contributors'))

    @Slot()
    def loadTranslations(self) -> None:
        if self._translations_started:
            return
        self._translations_started = True
        self._translation_status = _tr('Loading translation contributors…')
        self._translation_status_visible = True
        self.changed.emit()
        target = weakref.ref(self)

        def ready(people, complete):
            panel = target()
            if panel is None or not isValid(panel):
                return
            if not people:
                panel._translation_status = _tr(
                    'Unable to load translation contributors. Open the linked '
                    'repository to see everyone.')
                panel._translation_status_visible = True
                panel._translations_started = False
                panel.changed.emit()
                return
            panel._translation_status_visible = not complete
            panel._translation_status = _tr('Some contributors could not be loaded.')
            known = {item['name'].casefold() for item in panel._translations}
            for login in people:
                if login.casefold() in known:
                    continue
                panel._translations.append(_entry(
                    login, 'Translations', f'https://github.com/{login}',
                    remote=f'https://github.com/{login}'))
            panel._fetch_avatars(panel._translations)
            panel.changed.emit()
        ContributorMedia.instance().contributors(TRANSLATIONS_REPOSITORY, ready)

    # ---------- avatars ----------

    def avatarProvider(self):
        return self._provider

    def start_avatars(self) -> None:
        self._fetch_avatars(self._team)
        self._fetch_avatars(self._credits)
        self._fetch_avatars(self._translations)

    def _fetch_avatars(self, entries) -> None:
        """Load the GitHub portraits for ``entries`` (team, credits or translators).

        Translations arrive after ``start_avatars`` has run (the contributors
        API answers later), so this is also called again when they land.
        """
        target = weakref.ref(self)
        media = ContributorMedia.instance()
        requested = getattr(self, '_avatar_requests', None)
        if requested is None:
            requested = self._avatar_requests = set()
        for item in entries:
            remote = item.get('remote')
            url = _remote_avatar_url(remote) if remote else None
            if not url or item.get('avatarKind') == 'image':
                continue
            key = item['name']
            if key in requested:
                continue
            requested.add(key)

            def ready(data, key=key):
                panel = target()
                if panel is None or not isValid(panel) or not data:
                    return
                for group in (panel._team, panel._credits, panel._translations):
                    for entry in group:
                        if entry['name'] == key:
                            entry['avatarKind'] = 'image'
                            entry['avatarSource'] = panel._provider.add(data)
                panel.changed.emit()
            media.fetch(url, ready)


class _TextProxy:
    """Compatibility wrapper for the old QLabel attributes."""

    def __init__(self, controller: _SupportController):
        self._controller = controller

    def setText(self, text: str) -> None:
        self._controller.set_title(text)

    def text(self) -> str:
        return self._controller.title


class SupportPanel(QmlPage):
    contentHeightChanged = Signal()

    def __init__(self, parent=None, links=None, *, engine=None):
        self._controller = _SupportController()
        self.title = _TextProxy(self._controller)
        self._content_height = 0
        super().__init__(
            engine,
            "support_panel.qml",
            {"supportController": self._controller},
            parent=parent,
            clear_color="bg_primary",
            # Registered before the QML loads: the bundled portraits are
            # served through it from the first avatar.
            image_providers={
                "supportavatar": self._controller.avatarProvider()},
        )
        self.discord = getattr(links, 'discord', None)
        self.github = getattr(links, 'github', None)
        root = self.item
        if root is not None:
            root.contentHeightChanged.connect(self._sync_height)
            self._sync_height()
        self._controller.changed.connect(self._sync_height)
        self._controller.loadTranslations()
        self._controller.start_avatars()

    def _sync_height(self) -> None:
        root = self.item
        if root is not None:
            try:
                self._content_height = int(root.property('contentHeight') or 0)
            except (TypeError, ValueError):
                self._content_height = 0
        self.contentHeightChanged.emit()

    def _retheme(self) -> None:
        self.apply_theme()


class _LinksController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._counts = []
        for title in ('Tweaks', 'Daemons'):
            self._counts.append({
                "value": "0",
                "caption": _tr(title + ' enabled'),
                "tooltip": "",
            })
        self._links = []
        for title, icon, url in (
            ('Discord', ':/icon/discord.svg',
             'https://discord.gg/F7ssrHjdgK'),
            ('Source Code', ':/icon/github.svg',
             'https://github.com/GoldensHQ/GoldenNugget'),
            (TELEGRAM_LABEL, ':/icon/chat.svg', TELEGRAM_URL),
        ):
            self._links.append({
                "title": _tr(title),
                "iconPath": icon,
                "url": url,
            })

    @Property("QVariantList", notify=changed)
    def counts(self):
        return [dict(item) for item in self._counts]

    @Property("QVariantList", notify=changed)
    def links(self):
        return [dict(item) for item in self._links]

    def set_counts(self, counts, totals) -> None:
        for index, (key, _title) in enumerate(
                (("tweaks", 'Tweaks'), ("daemons", 'Daemons'))):
            self._counts[index]["value"] = str(counts.get(key, 0))
            self._counts[index]["tooltip"] = _tr('{0} available').format(
                totals.get(key, 0))
        self.changed.emit()

    @Slot(str)
    def open(self, url) -> None:
        if url:
            QDesktopServices.openUrl(QUrl(url))


class CommunityLinks(QmlPage):
    def __init__(self, parent=None, *, engine=None):
        self._controller = _LinksController()
        super().__init__(
            engine,
            "community_links.qml",
            {"linksController": self._controller},
            parent=parent,
            clear_color="bg_primary",
        )
        self.discord = self._controller._links[0]["url"]
        self.github = self._controller._links[1]["url"]

    def set_counts(self, counts, totals):
        self._controller.set_counts(counts, totals)

    def _retheme(self) -> None:
        self.apply_theme()
