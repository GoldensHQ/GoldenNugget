"""Small shared helpers for the QML migrations.

Every QML view runs inside a ``QQuickWidget`` (pages) or a ``QDialog`` that
hosts one (dialogs).  This module owns the boilerplate they all share: the
``qml`` file lookup, the colour dictionary exposed to QML as ``themePalette``,
the themed icon image provider and two tiny host bases.

Nothing here decides behavior: models and controllers stay in their own
modules, Qt-free where the architecture requires it.
"""

import os
import sys
import urllib.parse

from PySide6.QtCore import QEventLoop, QObject, QSize, Qt, QUrl, Signal, Slot
from PySide6.QtGui import QColor, QIcon, QImage, QPainter
from PySide6.QtQml import QQmlComponent, QQmlContext
from PySide6.QtQuick import QQuickImageProvider, QQuickView
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QDialog, QVBoxLayout, QWidget

from src.gui.theme import ColorThemeManager


def qml_url(name: str) -> QUrl:
    """Resolve a QML file under ``src/gui/qml`` (frozen builds use _MEIPASS)."""
    base = getattr(sys, "_MEIPASS", None)
    if base:
        path = os.path.join(base, "src", "gui", "qml", name)
    else:
        path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)), "qml", name)
    return QUrl.fromLocalFile(path)


def theme_palette() -> dict:
    """Colour slots shared by every QML view."""
    colors = ColorThemeManager.instance().colors
    return {
        "bg": colors.bg_primary,
        "elevated": colors.bg_elevated,
        "card": colors.bg_secondary,
        "chip": colors.bg_tertiary,
        "input": colors.bg_input,
        "text": colors.text_primary,
        "muted": colors.text_secondary,
        "border": colors.border,
        "divider": colors.divider,
        "surfaceHover": colors.surface_hover,
        "error": colors.error,
        "success": colors.success,
        "warning": colors.warning,
        "accent": colors.accent,
        "accentHover": colors.accent_hover,
        "onAccent": colors.text_inverse,
        "track": colors.bg_tertiary,
        "scrollbar": colors.scrollbar,
        "scrollbarPressed": colors.scrollbar_pressed,
        "dangerText": colors.danger_text,
    }


def _render_icon(resource_path: str, color: str, size: int) -> QImage:
    target = max(1, int(size))
    if resource_path.lower().endswith(".svg"):
        # Rasterise through the SVG engine at the requested size: decoding the
        # SVG as a QImage gives its tiny intrinsic bitmap, and upscaling that
        # made every large icon (the 120px connection placeholder, avatars)
        # visibly soft.
        image = QIcon(resource_path).pixmap(QSize(target, target)).toImage()
        if image.width() > target or image.height() > target:
            # QIcon may already return HiDPI pixels with a ratio attached;
            # keep exactly the device pixels the caller asked for.
            image = image.scaled(
                QSize(target, target),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
    else:
        # Same decode/trim cache the widget path uses: feature artwork is
        # 2048x2048 with transparent padding and is trimmed to its alpha bounds.
        from src.gui.theme import _artwork_image
        image = _artwork_image(resource_path, target)
        if not image.isNull():
            image = image.scaled(
                QSize(target, target),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation)
    if image.isNull():
        return QImage()
    image = image.convertToFormat(QImage.Format.Format_ARGB32)
    # Same policy as theme_pixmap: tint monochrome SVGs only. Raster artwork
    # (the coloured feature icons, portraits) keeps its own colours.
    if color and resource_path.lower().endswith(".svg"):
        painter = QPainter(image)
        painter.setCompositionMode(
            QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(image.rect(), QColor(color))
        painter.end()
    return image


class ThemedIconProvider(QQuickImageProvider):
    """``image://gnicon/<path>|<color>|<size>`` returning a tinted QImage."""

    def __init__(self):
        # A Python image provider must stay on the GUI thread. Qt serves an
        # asynchronous Image request on the QQuickPixmapReader thread, which
        # must acquire the GIL to enter requestImage; the GUI thread meanwhile
        # waits for that job inside QQuickPixmap::load while holding the GIL
        # (PySide does not release it around setSource). That lock-order
        # inversion freezes the app at startup, so a QML Image backed by one
        # of these providers must never set asynchronous: true.
        super().__init__(QQuickImageProvider.Image)
        self._cache: dict[tuple[str, str, int], QImage] = {}

    def requestImage(self, image_id, size, requested_size=None):
        raw = urllib.parse.unquote(str(image_id))
        path, _, rest = raw.partition("|")
        color, _, sized = rest.partition("|")
        try:
            pixels = int(sized) if sized else 20
        except ValueError:
            pixels = 20
        # QML passes the physical pixel size it wants for the current window
        # DPR in ``requested_size``. Honour it instead of the size baked into
        # the URL: the URL is evaluated once, possibly before a fractional
        # Wayland window gets its real scale factor (screen DPR 2 vs window
        # DPR 1.2), and QML divides the returned bitmap by the live DPR for
        # its implicit size. Returning a stale-resolution bitmap made dock
        # icons render too large (44px / 1.2 = 36.7 logical instead of 22).
        target = pixels
        if isinstance(requested_size, QSize):
            width = requested_size.width()
            height = requested_size.height()
            if width > 0 or height > 0:
                target = max(1, width, height)
        key = (path, color, target)
        image = self._cache.get(key)
        if image is None:
            image = _render_icon(path, color, target)
            self._cache[key] = image
        if isinstance(size, QSize):
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


class QmlIcons(QObject):
    """QML-facing URL builder for :class:`ThemedIconProvider`."""

    def __init__(self, widget=None):
        super().__init__(widget)
        self._widget = widget

    @Slot(str, str, int, result=str)
    def url(self, path: str, color: str, size: int = 20) -> str:
        # Views size icons in logical pixels; render the extra device pixels so
        # a Retina screen does not upscale a 1x bitmap.  QWidget exposes
        # devicePixelRatioF(), a QWindow only devicePixelRatio().
        ratio = 1.0
        if self._widget is not None:
            if hasattr(self._widget, "devicePixelRatioF"):
                ratio = self._widget.devicePixelRatioF()
            elif hasattr(self._widget, "devicePixelRatio"):
                ratio = self._widget.devicePixelRatio()
        pixels = max(1, round(int(size) * max(1.0, ratio)))
        token = urllib.parse.quote(f"{path}|{color}|{pixels}", safe="")
        return "image://gnicon/" + token


def install_context(quick) -> None:
    """Register the shared image provider and context properties on ``quick``."""
    engine = quick.engine()
    engine.addImageProvider("gnicon", ThemedIconProvider())
    context = engine.rootContext()
    context.setContextProperty("themePalette", theme_palette())
    context.setContextProperty("qmlIcons", QmlIcons(quick))


def _clear_color() -> QColor:
    return QColor(ColorThemeManager.instance().colors.bg_primary)


class QmlView(QWidget):
    """A ``QQuickWidget`` view hosted in a plain QWidget.

    Subclasses call :meth:`set_property` / :meth:`set_properties` after
    ``super().__init__`` (or pass them in) and override :meth:`_palette` when
    extra values belong in the theme payload.
    """

    def __init__(self, qml_name: str, properties: dict | None = None,
                 parent=None, *, clear_color: str | None = None,
                 image_providers: dict | None = None):
        super().__init__(parent)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.quick = QQuickWidget(self)
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        install_context(self.quick)
        for name, provider in (image_providers or {}).items():
            self.quick.engine().addImageProvider(name, provider)
        self._clear_color = clear_color
        for key, value in (properties or {}).items():
            self.set_property(key, value)
        self.quick.setSource(qml_url(qml_name))
        layout.addWidget(self.quick)
        self.apply_theme()

    def _palette(self) -> dict:
        return theme_palette()

    def set_property(self, key: str, value) -> None:
        if isinstance(value, QObject) and value.parent() is None:
            value.setParent(self)
        self.quick.engine().rootContext().setContextProperty(key, value)

    def set_properties(self, values: dict) -> None:
        for key, value in values.items():
            self.set_property(key, value)

    def apply_theme(self) -> None:
        """Push the current palette into QML and repaint the clear colour."""
        context = self.quick.engine().rootContext()
        context.setContextProperty("themePalette", self._palette())
        if self._clear_color:
            color = ColorThemeManager.instance().colors.text_primary
            value = getattr(ColorThemeManager.instance().colors,
                            self._clear_color, color)
            self.quick.setClearColor(QColor(value))
        else:
            self.quick.setClearColor(_clear_color())


def register_image_provider(engine, name: str, provider) -> None:
    """Add ``provider`` to ``engine`` once, however many pages ask for it."""
    registry = getattr(engine, "_gn_image_providers", None)
    if registry is None:
        registry = {}
        engine._gn_image_providers = registry
    if name in registry:
        return
    engine.addImageProvider(name, provider)
    registry[name] = provider


class QmlPage(QObject):
    """A page whose whole view is a QML item in the shared page stack.

    The QtWidgets host is gone: this object is the page controller, and the
    visual tree is a ``QQuickItem`` created from ``qml_name`` and parented
    into the stack root by :class:`src.gui.page_stack.PageStack`. Every page
    gets its own ``QQmlContext``, so two pages can both expose a ``controller``
    property without fighting over one engine context.
    """

    def __init__(self, engine, qml_name: str, properties: dict | None = None,
                 parent=None, *, image_providers: dict | None = None,
                 clear_color: str | None = None):
        super().__init__(parent)
        self._engine = engine
        self._clear_color = clear_color
        self._context = QQmlContext(engine.rootContext(), self)
        self._component = QQmlComponent(engine, qml_url(qml_name), self)
        for name, provider in (image_providers or {}).items():
            register_image_provider(engine, name, provider)
        for key, value in (properties or {}).items():
            self.set_property(key, value)
        if self._component.isError():
            raise RuntimeError(f"{qml_name}: {self._component.errorString()}")
        item = self._component.create(self._context)
        if item is None:
            raise RuntimeError(f"{qml_name}: {self._component.errorString()}")
        self.item = item
        self._fixed_size = None
        self._accessible_name = ""
        self._tooltip = ""
        self._applied_theme_revision = -1
        self.apply_theme()

    # ---------- context / theme ----------

    def _palette(self) -> dict:
        return theme_palette()

    def set_property(self, key: str, value) -> None:
        if isinstance(value, QObject) and value.parent() is None:
            value.setParent(self)
        self._context.setContextProperty(key, value)

    def set_properties(self, values: dict) -> None:
        for key, value in values.items():
            self.set_property(key, value)

    def apply_theme(self) -> None:
        self._context.setContextProperty("themePalette", self._palette())

    def _retheme(self) -> None:
        self.apply_theme()

    def mount_in(self, column) -> None:
        """Parent the item into a QML ``Column`` and keep its size in sync.

        Used for the card-style pages that live inside another page instead of
        the stack (apply's progress / Find My / result cards).
        """
        item = self.item
        item.setParentItem(column)

        def sync():
            try:
                item.setWidth(column.width())
                height = item.implicitHeight()
                if height > 0:
                    item.setHeight(height)
            except RuntimeError:
                pass

        column.widthChanged.connect(sync)
        item.implicitHeightChanged.connect(sync)
        sync()

    # ---------- page lifecycle (driven by PageStack) ----------

    def _live_item(self):
        """The QML root item, or None once Qt has deleted it during teardown."""
        try:
            return self.item
        except RuntimeError:
            return None

    def on_shown(self) -> None:
        item = self._live_item()
        if item is not None:
            item.setVisible(True)

    def on_hidden(self) -> None:
        item = self._live_item()
        if item is not None:
            item.setVisible(False)

    def show(self) -> None:
        item = self._live_item()
        if item is not None:
            item.setVisible(True)

    def hide(self) -> None:
        item = self._live_item()
        if item is not None:
            item.setVisible(False)

    def isVisible(self) -> bool:
        item = self._live_item()
        if item is None:
            return False
        try:
            return bool(item.isVisible())
        except RuntimeError:
            return False

    def setVisible(self, visible: bool) -> None:
        item = self._live_item()
        if item is not None:
            item.setVisible(bool(visible))

    def setEnabled(self, enabled: bool) -> None:
        item = self._live_item()
        if item is not None:
            item.setEnabled(bool(enabled))

    def update(self) -> None:
        return None

    # ---------- QWidget compatibility ----------
    #
    # Call sites built against the old QWidget hosts keep working without
    # pretending a QML item is a widget: the ones that only carry metadata are
    # stored here, the layout ones are inert (the QML owns layout).

    def setAccessibleName(self, name: str) -> None:
        self._accessible_name = str(name)

    def accessibleName(self) -> str:
        return self._accessible_name

    def setToolTip(self, text: str) -> None:
        self._tooltip = str(text)

    def toolTip(self) -> str:
        return self._tooltip

    def setSizePolicy(self, *args, **kwargs) -> None:
        return None

    def setMinimumHeight(self, height: int) -> None:
        item = self._live_item()
        if item is not None:
            item.setProperty("implicitHeight", int(height))

    def setFixedSize(self, width, height=None) -> None:
        if hasattr(width, "width"):
            width, height = width.width(), width.height()
        self._fixed_size = (int(width), int(height))
        item = self._live_item()
        if item is not None:
            item.setWidth(self._fixed_size[0])
            item.setHeight(self._fixed_size[1])

    def setAttribute(self, *args, **kwargs) -> None:
        return None

    def setFocus(self, reason=None) -> None:
        item = self._live_item()
        if item is not None:
            item.forceActiveFocus()

    def setFocusPolicy(self, policy) -> None:
        return None

    def parentWidget(self):
        parent = self.parent()
        return parent if isinstance(parent, QWidget) else None



class QmlDialog(QDialog):
    """Modal QDialog hosting a QQuickWidget (content entirely in QML)."""

    def __init__(self, qml_name: str, properties: dict | None = None,
                 parent=None, *, title: str = "", modal: bool = True,
                 size: tuple[int, int] | None = None,
                 clear_color: str = "bg_primary",
                 image_providers: dict | None = None):
        super().__init__(parent)
        self.setWindowTitle(title)
        self.setModal(modal)
        self._clear_color = clear_color
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.quick = QQuickWidget(self)
        self.quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        install_context(self.quick)
        for name, provider in (image_providers or {}).items():
            self.quick.engine().addImageProvider(name, provider)
        for key, value in (properties or {}).items():
            self.set_property(key, value)
        self.quick.setSource(qml_url(qml_name))
        layout.addWidget(self.quick)
        self.apply_theme()
        if size is not None:
            self.resize(*size)

    def _palette(self) -> dict:
        return theme_palette()

    def set_property(self, key: str, value) -> None:
        if isinstance(value, QObject) and value.parent() is None:
            value.setParent(self)
        self.quick.engine().rootContext().setContextProperty(key, value)

    def set_properties(self, values: dict) -> None:
        for key, value in values.items():
            self.set_property(key, value)

    def apply_theme(self) -> None:
        context = self.quick.engine().rootContext()
        context.setContextProperty("themePalette", self._palette())
        color = getattr(ColorThemeManager.instance().colors,
                        self._clear_color, ColorThemeManager.instance().colors.bg_primary)
        self.quick.setClearColor(QColor(color))


class QmlWindow(QQuickView):
    """A modal QML window with no QtWidgets host.

    Drop-in for :class:`QmlDialog` where the dialog is not itself embedded in a
    widget layout: the view is a plain ``QQuickView`` (a ``QWindow``), and
    :meth:`exec` runs a local event loop so the blocking call sites keep
    working.  The small QWidget compatibility surface (``setMinimumWidth``,
    ``activateWindow`` ...) exists only so migrated dialogs do not have to
    care which host they run on.
    """

    finished = Signal(int)

    def __init__(self, qml_name: str, properties: dict | None = None,
                 parent=None, *, title: str = "", modal: bool = True,
                 size: tuple[int, int] | None = None,
                 clear_color: str = "bg_primary",
                 image_providers: dict | None = None):
        super().__init__()
        self.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
        engine = self.engine()
        for name, provider in (image_providers or {}).items():
            engine.addImageProvider(name, provider)
        install_context(self)
        self._clear_color = clear_color
        self._result = 0
        self._done = False
        self._loop = None
        self._delete_on_close = False
        # Native prompts (QMessageBox/QFileDialog) still need a QWidget parent.
        self._widget_parent = parent if isinstance(parent, QWidget) else None
        self.setTitle(title)
        if modal:
            self.setModality(Qt.WindowModality.ApplicationModal)
        for key, value in (properties or {}).items():
            self.set_property(key, value)
        self.setSource(qml_url(qml_name))
        self.apply_theme()
        if size is not None:
            self.resize(*size)
        if parent is not None:
            self._center_on(parent)

    # ---------- theme / context ----------

    def _palette(self) -> dict:
        return theme_palette()

    def set_property(self, key: str, value) -> None:
        if isinstance(value, QObject) and value.parent() is None:
            value.setParent(self)
        self.engine().rootContext().setContextProperty(key, value)

    def set_properties(self, values: dict) -> None:
        for key, value in values.items():
            self.set_property(key, value)

    def apply_theme(self) -> None:
        context = self.engine().rootContext()
        context.setContextProperty("themePalette", self._palette())
        colors = ColorThemeManager.instance().colors
        color = getattr(colors, self._clear_color, colors.bg_primary)
        self.setColor(QColor(color))

    # ---------- modal result ----------

    def result(self) -> int:
        return self._result

    def done(self, result: int) -> None:
        if self._done:
            self.hide()
            return
        self._done = True
        self._result = int(result)
        self.finished.emit(self._result)
        loop, self._loop = self._loop, None
        if loop is not None:
            loop.quit()
        self.hide()

    def accept(self) -> None:
        self.done(1)

    def reject(self) -> None:
        self.done(0)

    def exec(self) -> int:
        self.show()
        self.requestActivate()
        if self._done:
            return self._result
        loop = QEventLoop()
        self._loop = loop
        loop.exec()
        return self._result

    def closeEvent(self, event) -> None:
        if not self._done:
            self.done(0)
        if self._delete_on_close:
            self.deleteLater()
        super().closeEvent(event)

    # ---------- QWidget compatibility ----------

    def _center_on(self, parent) -> None:
        try:
            if hasattr(parent, "windowHandle") and parent.windowHandle() is not None:
                rect = parent.windowHandle().geometry()
            elif hasattr(parent, "geometry"):
                rect = parent.geometry()
            else:
                return
            self.setPosition(
                rect.center().x() - self.width() // 2,
                rect.center().y() - self.height() // 2)
        except Exception:
            return

    def setMinimumSize(self, width, height=None) -> None:
        size = width if isinstance(width, QSize) else QSize(int(width), int(height))
        super().setMinimumSize(size)

    def setMaximumSize(self, width, height=None) -> None:
        size = width if isinstance(width, QSize) else QSize(int(width), int(height))
        super().setMaximumSize(size)

    def setMinimumWidth(self, width: int) -> None:
        self.setMinimumSize(QSize(int(width), self.minimumSize().height()))

    def setMinimumHeight(self, height: int) -> None:
        self.setMinimumSize(QSize(self.minimumSize().width(), int(height)))

    def setFixedWidth(self, width: int) -> None:
        self.setMinimumWidth(width)
        self.setMaximumWidth(width)

    def setMaximumWidth(self, width: int) -> None:
        self.setMaximumSize(QSize(int(width), self.maximumSize().height()))

    def setFixedSize(self, width: int, height: int) -> None:
        self.setMinimumSize(QSize(int(width), int(height)))
        self.setMaximumSize(QSize(int(width), int(height)))
        self.resize(int(width), int(height))

    def setAttribute(self, attribute, on: bool = True) -> None:
        if attribute == Qt.WidgetAttribute.WA_DeleteOnClose:
            self._delete_on_close = bool(on)

    def activateWindow(self) -> None:
        self.requestActivate()

    def setModal(self, modal: bool) -> None:
        self.setModality(Qt.WindowModality.ApplicationModal if modal
                         else Qt.WindowModality.NonModal)

    def setWindowTitle(self, title: str) -> None:
        self.setTitle(title)

    def windowTitle(self) -> str:
        return self.title()

    def setStyleSheet(self, _sheet: str) -> None:
        pass
