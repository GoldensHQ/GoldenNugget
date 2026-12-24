"""QML adapter for the Settings page.

The page keeps every decision (what a switch does, which dialogs open, which
values persist) in ``src/gui/ios/settings.py``. This module only owns the
plumbing: the QML view with its theme palette, and a controller object whose
slots the QML delegates call.
"""


from __future__ import annotations

from PySide6.QtCore import Property, QCoreApplication, QLocale, QObject, Signal, Slot

from src.gui.ios.settings_model import SettingsListModel
from src.gui.qml_support import QmlPage
from src.gui.theme.profiles import profiles
from src.gui.theme.theme_manager import ColorThemeManager


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class SettingsController(QObject):
    """QML-facing adapter: forwards row actions to the Settings page."""

    appearanceChanged = Signal()

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page
        self._theme = ColorThemeManager.instance()
        self._theme.theme_changed.connect(self.appearanceChanged)
        self.refresh_labels()

    def refresh_labels(self):
        ru = QLocale().language() == QLocale.Language.Russian
        self.labels = {
            "auto": "Автовыбор" if ru else _tr("Automatic"),
            "reset": "Сбросить" if ru else _tr("Reset"),
            "light": "Светлый" if ru else _tr("Light"),
            "dark": "Тёмный" if ru else _tr("Dark"),
            "system": "Системный" if ru else _tr("System"),
            "theme": "Тема" if ru else _tr("Theme"),
            "mode": "Режим" if ru else _tr("Mode"),
        }
        self.appearanceChanged.emit()

    @property
    def appearance_search(self):
        names = [p.name for p in profiles().values()]
        return " ".join(["appearance theme mode", *names, *self.labels.values()]).casefold()

    @Property("QVariantMap", notify=appearanceChanged)
    def appearance(self):
        tm = self._theme
        options = []
        for profile in profiles().values():
            colors = tm.preview_colors(profile)
            options.append(dict(key=profile.key, name=profile.name, metrics=profile.metrics,
                                bg=colors.bg_primary, card=colors.bg_secondary, chip=colors.bg_tertiary,
                                ink=colors.text_primary, muted=colors.text_secondary,
                                accent=colors.accent, border=colors.border))
        return dict(options=options, labels=self.labels, selected=tm.profile.key,
                    auto=tm.choice == "auto", detected=profiles()[tm.detected].name,
                    mode=tm.mode)

    @Slot(str)
    def selectTheme(self, key):
        self._theme.choose(key, self._theme.mode)

    @Slot(str)
    def selectMode(self, key):
        self._theme.choose(self._theme.choice, key)

    @Slot()
    def resetAppearance(self):
        self._theme.reset_appearance()

    @Slot(str, bool)
    def toggle(self, key: str, checked: bool) -> None:
        self._page._on_row_toggled(key, checked)

    @Slot(str)
    def activate(self, key: str) -> None:
        self._page._on_row_activated(key)

    @Slot(str, int)
    def button(self, key: str, index: int) -> None:
        self._page._on_row_button(key, index)

    @Slot(str, result=bool)
    def openOptionMenu(self, key: str) -> bool:
        if not self._theme.native_windows:
            return False
        from src.gui.theme.windows_native import popup
        row = self._page.model.row_for_key(key)
        if row is None or not row.enabled:
            return False
        items = [{"label": option, "checked": option == row.value, "action": True}
                 for option in row.options]
        index = popup(self._page.window, items)
        if index is None:
            return False
        if index >= 0:
            self.selectOption(key, index)
        return True

    @Slot(str, int)
    def selectOption(self, key: str, index: int) -> None:
        self._page._on_option_selected(key, index)

    @Slot(str, int)
    def selectItem(self, key: str, index: int) -> None:
        self._page._on_list_item_selected(key, index)

    @Slot(str, str)
    def textChanged(self, key: str, text: str) -> None:
        self._page._on_row_text(key, text)

    @Slot(str, bool)
    def setExpanded(self, key: str, expanded: bool) -> None:
        self._page._on_section_expanded(key, expanded)

    @Slot(str)
    def search(self, text: str) -> None:
        self._page._on_search(text)


class SettingsListView(QmlPage):
    """QML view: the search field and the settings list (``settings_list.qml``)."""

    def __init__(self, model: SettingsListModel, controller: SettingsController,
                 parent=None, *, engine=None):
        from awesomeui.liquid.controls import PAGE_BOTTOM_INSET

        self._model = model
        super().__init__(
            engine,
            "settings_list.qml",
            {
                "settingsModel": model,
                "settingsController": controller,
                "emptyHint": "",
                "wholeCardToggle": False,
                "searchPlaceholder": _tr("Search settings…"),
                # Room at the end of the list so the last row clears the dock.
                "bottomInset": PAGE_BOTTOM_INSET,
            },
            parent,
            clear_color="bg_primary",
        )

    def set_empty_hint(self, text: str) -> None:
        self.set_property("emptyHint", text)

    def set_whole_card_toggle(self, enabled: bool) -> None:
        self.set_property("wholeCardToggle", bool(enabled))

    def jump_to_row(self, row: int) -> None:
        root = self.item
        if root is None:
            return
        root.setProperty("jumpTarget", int(row))