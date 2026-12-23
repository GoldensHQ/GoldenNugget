"""Dedicated iOS-style preset manager page."""


from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QCoreApplication,
    QModelIndex,
    QObject,
    Qt,
    Signal,
    Slot,
)
from PySide6.QtWidgets import QMessageBox

from awesomeui.liquid.controls import PAGE_BOTTOM_INSET
from src.controllers.preset_manager import PresetManager
from src.gui.ios.preset_menu import (
    delete_preset_flow,
    export_preset_flow,
    import_preset_flow,
    load_preset_flow,
    partial_export_preset_flow,
    preset_subtitle,
    save_preset_flow,
)
from src.gui.qml_support import QmlPage


def _tr(text):
    return QCoreApplication.translate("Nugget", text)


class _PresetModel(QAbstractListModel):
    RowName = Qt.ItemDataRole.UserRole + 1
    RowDescription = Qt.ItemDataRole.UserRole + 2
    RowSubtitle = Qt.ItemDataRole.UserRole + 3

    def __init__(self, parent=None):
        super().__init__(parent)
        self._rows = []

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self._rows)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._rows):
            return None
        meta = self._rows[index.row()]
        if role == self.RowName:
            return meta["name"]
        if role == self.RowDescription:
            return meta.get("description", "")
        if role == self.RowSubtitle:
            return preset_subtitle(meta)
        return None

    def roleNames(self):
        return {
            self.RowName: b"rowName",
            self.RowDescription: b"rowDescription",
            self.RowSubtitle: b"rowSubtitle",
        }

    def set_rows(self, rows):
        self.beginResetModel()
        self._rows = list(rows)
        self.endResetModel()

    def name_at(self, row):
        if 0 <= row < len(self._rows):
            return self._rows[row]["name"]
        return ""


class _PresetsController(QObject):
    changed = Signal()
    draftCleared = Signal()

    _ACTIONS = (
        "save", "load", "preview", "delete", "refresh", "export",
        "partialExport", "import", "share", "importCode", "submitToCatalog",
        "browseCatalog",
    )

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page
        self._draft_name = ""
        self._draft_description = ""
        self._selected = -1

    @Property(bool, notify=changed)
    def autosave(self):
        return bool(self._page.window.device_manager.pref_manager.tweak_autosave)

    @Slot(bool)
    def setAutosave(self, checked):
        pref = self._page.window.device_manager.pref_manager
        pref.tweak_autosave = bool(checked)
        self._page.window.settings.setValue("tweak_autosave", bool(checked))
        self._page.window._sync_settings()
        self.changed.emit()

    @Property(str, notify=changed)
    def draftName(self):
        return self._draft_name

    @Slot(str)
    def setDraftName(self, text):
        self._draft_name = text or ""

    @Property(str, notify=changed)
    def draftDescription(self):
        return self._draft_description

    @Slot(str)
    def setDraftDescription(self, text):
        self._draft_description = text or ""

    @Property(int, notify=changed)
    def selectedIndex(self):
        return self._selected

    @Slot(int)
    def selectRow(self, index):
        self._selected = int(index)
        self.changed.emit()

    def selected_name(self):
        return self._page._model.name_at(self._selected) if self._selected >= 0 else ""

    def reset_selection(self):
        self._selected = -1
        self.changed.emit()

    def clear_draft(self):
        self._draft_name = ""
        self._draft_description = ""
        self.draftCleared.emit()
        self.changed.emit()

    @Slot(str)
    def trigger(self, action):
        handler = {
            "save": self._page._save,
            "load": self._page._load,
            "preview": self._page._preview,
            "delete": self._page._delete,
            "refresh": self._page.refresh,
            "export": self._page._export,
            "partialExport": self._page._partial_export,
            "import": self._page._import,
            "share": self._page._share,
            "importCode": self._page._import_code,
            "submitToCatalog": self._page._submit_to_catalog,
            "browseCatalog": self._page._browse_catalog,
        }.get(action)
        if handler is not None:
            handler()


class IOSPresetsPage(QmlPage):
    """Full preset workflow, separate from general application settings."""

    def __init__(self, window, parent=None):
        self.window = window
        self.preset_manager = PresetManager()
        self._model = _PresetModel()
        self._controller = _PresetsController(self)
        self._texts = {
            "sectionPresets": _tr("Presets"),
            "intro": _tr("Save, switch and share complete tweak configurations."),
            "autosave": _tr("Save tweaks automatically"),
            "catalogCard": _tr("Presets made by the community, reviewed by the team"),
            "browseCatalog": _tr("Browse Catalog"),
            "presetNamePlaceholder": _tr("Preset name"),
            "descriptionPlaceholder": _tr("Description (optional)"),
            "savePreset": _tr("Save Preset"),
            "sectionSaved": _tr("Saved presets"),
            "load": _tr("Load"),
            "preview": _tr("Preview"),
            "delete": _tr("Delete"),
            "refresh": _tr("Refresh"),
            "export": _tr("Export"),
            "partialExport": _tr("Partial Export"),
            "importPreset": _tr("Import"),
            "shareCode": _tr("Share Code"),
            "importCode": _tr("Import Code"),
            "submitCatalog": _tr("Submit to Catalog"),
            "empty": _tr("No saved presets yet. Save the current tweaks above or import a preset."),
        }
        super().__init__(
            window.ios_pages.qml_engine(),
            "presets.qml",
            {
                "texts": self._texts,
                "presetController": self._controller,
                "presetModel": self._model,
                "bottomInset": PAGE_BOTTOM_INSET,
            },
            parent=parent,
            clear_color="bg_primary",
        )
        self.setObjectName("iosContainer")
        self.refresh()

    def _selected_name(self):
        return self._controller.selected_name()

    def _require_selection(self, action):
        name = self._selected_name()
        if not name:
            QMessageBox.warning(
                self.window, _tr(action), _tr("Select a preset first."))
        return name

    @Slot()
    def refresh(self):
        rows = [meta for meta in self.preset_manager.list_presets_with_metadata()
                if not meta["name"].startswith("__")]
        self._model.set_rows(rows)
        self._controller.reset_selection()

    def _save(self):
        if save_preset_flow(self.window, self.window, self.preset_manager,
                            self._controller.draftName,
                            self._controller.draftDescription):
            self._controller.clear_draft()
            self.refresh()

    def _load(self):
        name = self._require_selection("Load Preset")
        if name:
            load_preset_flow(self.window, self.window, self.preset_manager, name)

    def _delete(self):
        name = self._require_selection("Delete Preset")
        if name and delete_preset_flow(self.window, self.preset_manager, name):
            self.refresh()

    def _export(self):
        name = self._require_selection("Export Preset")
        if name:
            export_preset_flow(self.window, self.preset_manager, name)

    def _partial_export(self):
        name = self._require_selection("Partial Export")
        if name:
            partial_export_preset_flow(self.window, self.preset_manager, name)

    def _import(self):
        if import_preset_flow(self.window, self.preset_manager):
            self.refresh()

    def _share(self):
        name = self._require_selection("Share Preset")
        if name:
            from src.gui.dialogs.share_preset import share_preset_flow
            share_preset_flow(self.window, self.preset_manager, name)

    def _import_code(self):
        from src.gui.dialogs.share_preset import import_code_flow
        if import_code_flow(self.window, self.preset_manager, self.window):
            self.refresh()

    def _browse_catalog(self):
        show = getattr(self.window, "show_ios_page", None)
        if show is not None and hasattr(self.window, "ios_catalog"):
            show(self.window.ios_pages.indexOf(self.window.ios_catalog))
            return
        from src.gui.dialogs.preset_catalog import browse_catalog_flow
        if browse_catalog_flow(self.window, self.preset_manager, self.window):
            self.refresh()

    def _submit_to_catalog(self):
        name = self._require_selection("Submit to Catalog")
        if name:
            from src.gui.dialogs.preset_catalog import submit_preset_flow
            submit_preset_flow(self.window, self.preset_manager, name, self.window)

    def _preview(self):
        name = self._require_selection("Preview")
        data = self.preset_manager.read_preset(name) if name else None
        if data is None:
            return
        from src.gui.dialogs.device_twin import show_twin
        manager = self.window.device_manager
        show_twin(self, data["tweaks"], manager.get_current_device_version() or "",
                  manager.get_current_device_model() or "", title=name)

    def _retheme(self):
        self.apply_theme()
