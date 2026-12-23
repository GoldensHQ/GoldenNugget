"""Community Catalog page: the preset and template catalog as its own page."""


from src.gui.dialogs.preset_catalog import (
    CatalogDialog,
    _device_context,
    refresh_template_list,
)
from src.gui.qml_support import QmlPage
from src.gui.theme.theme_manager import connect_visible_theme


class IOSCatalogPage(QmlPage):
    """The catalog QML item, driven by an embedded CatalogDialog.

    The dialog is built when the page is first shown so the catalog is only
    downloaded once someone opens it. A different iPhone rebuilds it, since
    the iOS filter and risk verdicts depend on the device.
    """

    def __init__(self, window, parent=None):
        self.window = window
        version, model, hotload = _device_context(window)
        self._device = (version, model)
        self.panel = CatalogDialog(
            window.preset_manager, version, model, hotload,
            window, embedded=True)
        super().__init__(
            window.ios_pages.qml_engine(),
            "preset_catalog.qml",
            self.panel._view_properties(),
            parent=parent,
        )
        self.panel.on_change = self._on_change
        self.panel._view = self
        connect_visible_theme(self)

    def on_shown(self):
        super().on_shown()
        self.ensure_panel()

    def on_hidden(self):
        super().on_hidden()
        home = getattr(self.window, "ios_home", None)
        if home is not None and hasattr(home, "refresh_catalog_badge"):
            home.refresh_catalog_badge()

    def ensure_panel(self):
        version, model, hotload = _device_context(self.window)
        if self.panel is not None and self._device == (version, model):
            return self.panel
        if self.panel is not None:
            self.panel.stop()
            self.panel.deleteLater()
        self._device = (version, model)
        # The window's shared PresetManager (MainWindow.__init__), not the
        # presets page's: reaching into ``window.ios_presets`` here builds the
        # whole page from inside a page hook, and a failed lazy build used to
        # leave the attribute permanently unresolvable (AttributeError crash).
        self.panel = CatalogDialog(
            self.window.preset_manager, version, model, hotload,
            self.window, embedded=True)
        self.panel.on_change = self._on_change
        self.panel._view = self
        self.set_property("catalogController", self.panel._controller)
        self.set_property("texts", self.panel._texts())
        return self.panel

    def _on_change(self):
        # Probe form: a plain getattr here would BUILD the presets page from
        # inside this callback (see MainWindow.built_page).
        presets = self.window.built_page("ios_presets")
        if presets is not None and hasattr(presets, "refresh"):
            presets.refresh()
        if self.panel is not None and self.panel.added_templates:
            refresh_template_list(self.window)
