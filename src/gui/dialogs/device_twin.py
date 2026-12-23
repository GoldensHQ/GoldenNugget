"""Dialog around the digital twin: the two screens plus what they do and do not show."""

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot, Qt, QThread

from src.gui.ios.device_twin import TwinScene
from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme
from src.utils.thread_affinity import pin_backend_thread


def _tr(text):
    return QCoreApplication.translate("DeviceTwin", text)


def legend_text(state) -> str:
    lines = []
    if state.shown:
        lines.append(_tr("On the preview: {0}.").format(", ".join(state.shown)))
    else:
        lines.append(_tr("None of the selected tweaks change how the screens look."))
    if state.not_shown:
        lines.append(_tr("{0} more tweak(s) change behaviour, not looks, so they are not drawn.").format(
            state.not_shown))
    lines.append(_tr("This is a drawing to compare looks, not a screenshot of your iPhone."))
    return "\n".join(lines)


class _TwinDialogController(QObject):
    changed = Signal()

    def __init__(self, dialog, title, state, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._heading = title
        self._legend = legend_text(state)
        self._close_text = QCoreApplication.translate("Nugget", "Close")

    @Property(str, notify=changed)
    def heading(self) -> str:
        return self._heading

    @Property(str, notify=changed)
    def legend(self) -> str:
        return self._legend

    @Property(str, notify=changed)
    def closeText(self) -> str:
        return self._close_text

    def update(self, state) -> None:
        self._legend = legend_text(state)
        self.changed.emit()

    @Slot()
    def accept(self) -> None:
        self._dialog.accept()


class _TwinSceneProxy:
    """Compatibility object for callers that used ``dialog.view``."""

    def __init__(self, dialog):
        self._dialog = dialog

    @property
    def state(self):
        return self._dialog._scene.state

    def set_state(self, state) -> None:
        self._dialog.set_state(state)

    def update(self) -> None:
        self._dialog._scene.changed.emit()


class DeviceTwinDialog(QmlWindow):
    def __init__(self, state, title="", parent=None):
        self._title = title or _tr("iPhone Preview")
        self._scene = TwinScene(state)
        self._controller = _TwinDialogController(self, self._title, state)
        super().__init__(
            "device_twin_dialog.qml",
            {"dialogController": self._controller, "twinScene": self._scene},
            parent=parent,
            title=self._title,
            size=(760, 860),
            clear_color="bg_primary",
        )
        self._scene.setParent(self)
        self._controller.setParent(self)
        self.setModal(True)
        self.view = _TwinSceneProxy(self)
        self._retheme()
        connect_visible_theme(self)

    def set_state(self, state) -> None:
        self._scene.set_state(state)
        self._controller.update(state)

    def _retheme(self):
        self.apply_theme()
        self._scene.changed.emit()


class _IconFetchThread(QThread):
    """Reads the stock app icons off the iPhone without blocking the dialog."""
    fetched = Signal(dict)

    def __init__(self, udid, version, parent=None):
        super().__init__(parent)
        self.udid, self.version = udid, version

    def run(self):
        pin_backend_thread()
        import asyncio
        import logging

        from src.controllers.device_icons import fetch_icons
        try:
            icons = asyncio.run(fetch_icons(self.udid, self.version))
        except Exception as error:
            logging.getLogger("GoldenNugget.preview").info("Could not read app icons: %s", error)
            return
        if icons:
            self.fetched.emit(icons)


def show_twin(parent, tweaks_data, version="", model="", build="", wallpaper=None, title="",
              udid=None):
    from src.gui.ios.device_twin import build_state
    state = build_state(tweaks_data, version, model, build, wallpaper)
    fetcher = None
    if udid:
        from src.controllers.device_icons import cached_icons
        state.stock_icons = cached_icons(udid, version)
    dialog = DeviceTwinDialog(state, title, parent)
    if udid and not state.stock_icons:
        fetcher = _IconFetchThread(udid, version, dialog)

        def use_icons(icons):
            state.stock_icons = icons
            dialog.view.set_state(state)

        fetcher.fetched.connect(use_icons)
        fetcher.start()
    dialog.exec()
    if fetcher is not None:
        fetcher.wait()
    dialog.deleteLater()
    return state


def show_current_twin(window, parent=None):
    """Twin for the current selection on the connected (or a default) iPhone."""
    from src.controllers.hotload import HotLoad
    from src.controllers.preset_manager import PresetManager
    from src.gui.ios.device_twin import current_wallpaper
    manager = window.device_manager
    version = manager.get_current_device_version() or ""
    model = manager.get_current_device_model() or ""
    build = ""
    try:
        build = manager.data_singleton.current_device.build or ""
    except AttributeError:
        pass
    hotload = HotLoad(manager.pref_manager.settings)
    context = dict(device_version=version, device_model=model)
    hidden = hotload.hidden_tweak_names(**context)
    data = {name: entry for name, entry in PresetManager()._serialize()["tweaks"].items()
            if name not in hidden and hotload.rule_for(name, **context) is None}
    return show_twin(parent or window, data, version, model, build, current_wallpaper(),
                     udid=manager.get_current_device_udid())
