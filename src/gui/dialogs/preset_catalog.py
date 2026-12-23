"""Browse the community preset catalog, and submit a preset to it.

The catalog window has two lists: presets (share codes) and .batter
templates. A template is downloaded by id, checked against the size and
SHA-256 in the index, stored in the app's data folder and added to the
Templates list; nothing is applied until the user presses Apply.

Both dialogs draw their content from ``src/gui/qml/preset_catalog.qml`` and
``src/gui/qml/submit_preset.qml``; the catalog state, the network access and
the preset/template handling stay in this module.
"""

import time

from PySide6.QtCore import Property, QCoreApplication, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import QMessageBox, QWidget

from src.controllers import preset_catalog, share_code
from src.controllers.risk_assessment import RiskLevel
from src.gui.qml_support import QmlWindow
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme

AUTHOR_KEY = "catalog_author"
RISK_ROWS = 4
_RISK_SLOTS = {RiskLevel.LOW: "success", RiskLevel.MEDIUM: "warning", RiskLevel.HIGH: "error"}


def _tr(text):
    return QCoreApplication.translate("PresetCatalog", text)


def _error_text(error):
    context = "ShareCode" if isinstance(error, share_code.ShareCodeError) else "PresetCatalog"
    return QCoreApplication.translate(context, str(error))


def _size_text(size):
    if size >= 1048576:
        return _tr("{0} MB").format(f"{size / 1048576:.1f}")
    return _tr("{0} KB").format(max(1, round(size / 1024)))


def _risk_payload(report):
    """(verdict, colour, reason rows) shared by the risk cards."""
    factors = report.sorted_factors()
    if not factors:
        rows = [QCoreApplication.translate(
            "RiskAssessment", "Nothing in this selection is known to cause problems.")]
    else:
        rows = ["• " + factor.text for factor in factors[:RISK_ROWS]]
        if len(factors) > RISK_ROWS:
            rows.append(QCoreApplication.translate(
                "RiskAssessment", "…and {0} more").format(len(factors) - RISK_ROWS))
    color = getattr(ColorThemeManager.instance().colors, _RISK_SLOTS[report.level])
    return report.level.label(), color, rows


def add_template(path, device_version=""):
    """Add a downloaded template to the Templates list, replacing an older copy."""
    from src.tweaks.posterboard.template_file import TemplateFile
    from src.tweaks.tweaks import TweakID, tweaks
    holder = tweaks[TweakID.Templates]
    template = TemplateFile(path, device_version=device_version or None)
    for old in [item for item in holder.templates if getattr(item, "path", None) == path]:
        holder.templates.remove(old)
        if hasattr(old, "clean_files"):
            old.clean_files()
    holder.templates.append(template)
    return template


def _device_context(window):
    """(iOS version, model, HotLoad or None) of the connected iPhone."""
    manager = getattr(window, "device_manager", None)
    if manager is None:
        return "", "", None
    from src.controllers.hotload import HotLoad
    return (manager.get_current_device_version() or "", manager.get_current_device_model() or "",
            HotLoad(manager.pref_manager.settings))


class _CatalogController(QObject):
    """QML-facing state and actions of the catalog view."""

    changed = Signal()

    def __init__(self, dialog, parent=None):
        super().__init__(parent)
        self._dialog = dialog

    # ---------- list / filters ----------

    @Property("QVariantList", notify=changed)
    def rows(self):
        return self._dialog._rows

    @Property(str, notify=changed)
    def selectedId(self):
        return self._dialog._selected_id or ""

    @Property(bool, notify=changed)
    def showingTemplates(self):
        return self._dialog.showing_templates()

    @Property(bool, notify=changed)
    def compatibleVisible(self):
        return bool(self._dialog.device_version)

    @Property(bool, notify=changed)
    def compatibleChecked(self):
        return self._dialog._compatible

    @Property(bool, notify=changed)
    def refreshEnabled(self):
        return self._dialog._refresh_enabled

    @Property(str, notify=changed)
    def statusText(self):
        return self._dialog._status_text

    @Property(bool, notify=changed)
    def statusVisible(self):
        return self._dialog._status_visible

    # ---------- detail ----------

    @Property(str, notify=changed)
    def titleText(self):
        return self._dialog._detail["title"]

    @Property(str, notify=changed)
    def metaText(self):
        return self._dialog._detail["meta"]

    @Property(str, notify=changed)
    def descriptionText(self):
        return self._dialog._detail["description"]

    @Property(bool, notify=changed)
    def descriptionVisible(self):
        return bool(self._dialog._detail["description"])

    @Property(str, notify=changed)
    def writesText(self):
        return self._dialog._detail["writes"]

    @Property(bool, notify=changed)
    def writesVisible(self):
        return bool(self._dialog._detail["writes"])

    @Property(str, notify=changed)
    def importText(self):
        return self._dialog._detail["import"]

    @Property(bool, notify=changed)
    def importEnabled(self):
        return bool(self._dialog._detail["actions"])

    @Property(bool, notify=changed)
    def previewVisible(self):
        return bool(self._dialog._detail["preview"])

    @Property(str, notify=changed)
    def riskTitle(self):
        return self._dialog._detail["risk"][0]

    @Property(str, notify=changed)
    def riskColor(self):
        return self._dialog._detail["risk"][1]

    @Property("QVariantList", notify=changed)
    def riskFactors(self):
        return self._dialog._detail["risk"][2]

    @Property(bool, notify=changed)
    def riskVisible(self):
        return bool(self._dialog._detail["risk"][0])

    # ---------- actions ----------

    @Slot(str)
    def setKind(self, kind):
        self._dialog._kind = "templates" if kind == "templates" else "presets"
        self._dialog._fill_list()

    @Slot(str)
    def setSearch(self, text):
        self._dialog._search = text or ""
        self._dialog._fill_list()

    @Slot(bool)
    def setCompatibleOnly(self, checked):
        self._dialog._compatible = bool(checked)
        self._dialog._fill_list()

    @Slot(str)
    def selectEntry(self, entry_id):
        self._dialog._selected_id = entry_id or None
        self._dialog._show_selected()

    @Slot()
    def refresh(self):
        self._dialog.fetch()

    @Slot()
    def preview(self):
        self._dialog._preview()

    @Slot()
    def importEntry(self):
        self._dialog._import()

    @Slot()
    def openRepo(self):
        self._dialog._open_repo()

    @Slot()
    def closeDialog(self):
        self._dialog.done(1)


class _CatalogWindow(QmlWindow):
    """Standalone catalog: the same QML and controller as the embedded view."""

    def __init__(self, dialog: "CatalogDialog", parent=None):
        self._dialog = dialog
        super().__init__(
            "preset_catalog.qml",
            dialog._view_properties(embedded=False),
            parent=parent,
            title=dialog._title,
            size=(900, 640),
            clear_color="bg_primary",
        )
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()
        self._dialog._controller.changed.emit()


class CatalogDialog(QObject):
    """List on the left, the selected preset with its risk on the right.

    The content is QML. ``embedded=True`` means the Community Catalog page
    owns the QML item and this object only supplies its controller/state; the
    standalone mode opens as a pure QML window through :meth:`exec`.
    """

    def __init__(self, preset_manager, device_version="", device_model="", hotload=None,
                 parent=None, fetch=True, embedded=False):
        super().__init__(parent)
        self._parent_widget = parent if isinstance(parent, QWidget) else None
        # embedded: a plain widget on the Community Catalog page, whose nav bar
        # already shows the title and which has nothing to close
        self.embedded = embedded
        self.on_change = None   # called after an import or an added template
        self.pm = preset_manager
        self.device_version = device_version
        self.device_model = device_model
        self.hotload = hotload
        self.entries = []
        self.templates = []
        self.imported = []
        self.added_templates = []
        self.installed = {}     # see preset_catalog.installed_items
        self.add_template = add_template
        self._download = None
        self._reply = None
        self._saved_at = 0
        self._host = None
        self._refresh_enabled = True
        self._search = ""
        self._compatible = bool(device_version)
        self._kind = "presets"
        self._selected_id = None
        self._rows = []
        self._status_text = ""
        self._status_visible = False
        self._detail = {
            "title": "", "meta": "", "description": "", "writes": "",
            "import": _tr("Import"), "preview": False, "actions": False,
            "risk": ("", "", []),
        }
        self._title = _tr("Community Catalog")
        self._controller = _CatalogController(self)
        self._view = None
        self._retheme()
        self._show_selected()

        cached, saved_at = preset_catalog.read_cache()
        if cached is not None:
            self.load_data(cached, saved_at=saved_at)
        if fetch:
            self.fetch()

    # ---------- view plumbing ----------

    def _view_properties(self, embedded=None):
        """Context properties shared by the embedded view and the standalone window."""
        return {
            "catalogController": self._controller,
            "texts": self._texts(),
            "embedded": self.embedded if embedded is None else embedded,
        }

    def _texts(self):
        return {
            "heading": _tr("Community Catalog"),
            "intro": _tr("Presets and templates shared by the community and reviewed by the "
                         "GoldenNugget team. Nothing reaches your iPhone until you apply."),
            "presets": _tr("Presets"),
            "templates": _tr("Templates"),
            "search": _tr("Search by name, author or tag"),
            "compatibleOnly": _tr("Only for iOS {0}").format(self.device_version),
            "refresh": _tr("Refresh"),
            "howToSubmit": _tr("How to Submit…"),
            "close": _tr("Close"),
            "preview": QCoreApplication.translate("DeviceTwin", "Preview on iPhone"),
            "noPresets": _tr("No presets found"),
            "noTemplates": _tr("No templates found"),
        }

    def _retheme(self):
        if self._view is not None:
            self._view.apply_theme()
        if self._host is not None:
            self._host.apply_theme()
        self._controller.changed.emit()

    def _notify(self):
        self._controller.changed.emit()

    def _ui_parent(self):
        """What a nested dialog should be centered on: the open window, if any."""
        return self._host if self._host is not None else self._parent_widget

    def _prompt_parent(self):
        """A QWidget parent for native prompts (a QWindow cannot parent one)."""
        host = self._host
        widget = getattr(host, "_widget_parent", None) if host is not None else None
        return widget if widget is not None else self._parent_widget

    def _exec(self) -> int:
        """Run the standalone catalog as a QML window; embedded pages never call this."""
        if self.embedded:
            return 0
        host = _CatalogWindow(self, self._parent_widget)
        self._host = host
        try:
            return int(host.exec())
        finally:
            self._host = None
            host.deleteLater()

    def exec(self) -> int:
        return self._exec()

    def done(self, result):
        """Close the standalone window; the embedded page stays where it is."""
        self.stop()
        host, self._host = self._host, None
        if host is not None:
            host.done(1 if result else 0)

    # ---------- loading ----------

    def fetch(self):
        if self._reply is not None:
            return
        if not hasattr(self, "_nam"):
            self._nam = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(preset_catalog.INDEX_URL))
        request.setRawHeader(b"User-Agent", b"GoldenNugget")
        request.setTransferTimeout(15000)
        self._reply = self._nam.get(request)
        self._reply.downloadProgress.connect(self._on_progress)
        self._reply.finished.connect(self._on_finished)
        self._refresh_enabled = False
        if not self.entries and not self.templates:
            self._status_text = _tr("Loading the catalog…")
            self._status_visible = True
        self._notify()

    def _on_progress(self, received, _total):
        if received > preset_catalog.MAX_INDEX_BYTES and self._reply is not None:
            self._reply.abort()

    def _on_finished(self):
        reply, self._reply = self._reply, None
        self._refresh_enabled = True
        self._notify()
        if reply is None:
            return
        data = bytes(reply.readAll())
        error = reply.error()
        message = reply.errorString()
        reply.deleteLater()
        if error != QNetworkReply.NetworkError.NoError:
            self._offline(message)
            return
        if self.load_data(data):
            preset_catalog.write_cache(data)

    def _offline(self, message):
        if self.entries or self.templates:
            self._status_text = _tr(
                "Could not reach the catalog, so this is the copy saved on {0}.").format(
                time.strftime("%Y-%m-%d", time.localtime(self._saved_at))) if self._saved_at else message
        else:
            self._status_text = _tr("Could not load the catalog: {0}").format(message)
        self._status_visible = True
        self._notify()

    def load_data(self, data, saved_at=0):
        """Show the presets in index.json ``data``; returns False when it is unusable."""
        try:
            entries, templates, rejected = preset_catalog.parse_catalog(
                data, self.pm._valid_import_structure)
        except preset_catalog.CatalogError as error:
            if not self.entries and not self.templates:
                self._offline(_error_text(error))
            return False
        self.entries = entries
        self.templates = templates
        self._saved_at = saved_at
        self._rejected = rejected
        self._published_at = preset_catalog.index_generated(data)
        self.refresh_installed()
        return True

    def refresh_installed(self):
        """Re-read what is imported or downloaded, for the update marks."""
        self.installed = preset_catalog.installed_items(self.pm)
        text = _tr("{0} preset(s) and {1} template(s) in the catalog.").format(
            len(self.entries), len(self.templates))
        published = getattr(self, "_published_at", 0) or 0
        if published:
            text += " " + _tr("Published {0}.").format(
                time.strftime("%Y-%m-%d", time.localtime(published)))
        if getattr(self, "_rejected", 0):
            text += " " + _tr("{0} damaged entry(s) were skipped.").format(self._rejected)
        updates = self.update_count()
        if updates:
            text += " " + _tr("{0} update(s) available.").format(updates)
        self._status_text = text
        self._status_visible = True
        self._fill_list()

    def update_count(self):
        return preset_catalog.count_updates(self.entries + self.templates, self.installed)

    def status_of(self, entry):
        return preset_catalog.entry_status(entry, self.installed)

    def showing_templates(self):
        return self._kind == "templates"

    def _source(self):
        return self.templates if self.showing_templates() else self.entries

    def visible_entries(self):
        version = self.device_version if self._compatible else ""
        query = self._search
        return [entry for entry in self._source() if entry.supports(version) and entry.matches(query)]

    def _fill_list(self):
        selected = self.selected_entry()
        rows = []
        for entry in self.visible_entries():
            mark = {preset_catalog.UPDATE: "  ·  " + _tr("Update available"),
                    preset_catalog.INSTALLED: "  ·  ✓"}.get(self.status_of(entry)[0], "")
            if entry.untested:
                mark += "  ·  ⚠ " + _tr("Not tested on a device")
            rows.append({
                "id": entry.id,
                "name": entry.name,
                "author": entry.author,
                "mark": mark,
                "tooltip": ", ".join(entry.tags),
            })
        self._rows = rows
        known = {row["id"] for row in rows}
        if selected is not None and selected.id in known:
            self._selected_id = selected.id
        elif rows:
            self._selected_id = rows[0]["id"]
        else:
            self._selected_id = None
        self._show_selected()

    def selected_entry(self):
        entry_id = self._selected_id
        return next((entry for entry in self._source() if entry.id == entry_id), None)

    def _show_selected(self):
        from src.controllers.risk_assessment import assess
        entry = self.selected_entry()
        templates = self.showing_templates()
        state = self.status_of(entry)[0] if entry is not None else None
        if state == preset_catalog.UPDATE:
            import_text = _tr("Update")
        elif state == preset_catalog.INSTALLED:
            import_text = _tr("Download Again") if templates else _tr("Import Again")
        else:
            import_text = _tr("Download and Add") if templates else _tr("Import")
        detail = {
            "title": "", "meta": "", "description": "", "writes": "",
            "import": import_text, "preview": not templates,
            "actions": entry is not None and self._download is None,
            "risk": ("", "", []),
        }
        if entry is None:
            detail["title"] = (_tr("No templates found") if templates
                               else _tr("No presets found")) if self._source() else ""
            self._detail = detail
            self._notify()
            return
        detail["title"] = entry.name
        parts = [_tr("by {0}").format(entry.author),
                 _tr("{0} tweak(s)").format(entry.tweak_count)]
        if templates:
            parts.append(_size_text(entry.size))
        if entry.ios_range():
            parts.append(_tr("iOS {0}").format(entry.ios_range()))
        if entry.tags:
            parts.append(", ".join(entry.tags))
        if entry.untested:
            parts.append("⚠ " + _tr("not tested on a device by its author"))
        if state == preset_catalog.UPDATE:
            parts.append(_tr("a newer version than yours"))
        elif state == preset_catalog.INSTALLED:
            parts.append(_tr("already added") if templates else _tr("already imported"))
        detail["meta"] = "  ·  ".join(parts)
        detail["description"] = entry.description
        if templates:
            detail["writes"] = self._writes_text(entry)
        else:
            report = assess(self._tweaks(entry), self.device_version, self.device_model,
                            hotload=self.hotload)
            detail["risk"] = _risk_payload(report)
        self._detail = detail
        self._notify()

    @staticmethod
    def _writes_text(entry):
        lines = []
        if entry.domain:
            lines.append(_tr("Restores its own files to {0}.").format(entry.domain))
        if entry.writes:
            lines.append(_tr("What its tweaks write on the iPhone:"))
            lines += [f"• {label}: " + ", ".join(paths) for label, paths in entry.writes]
        return "\n".join(lines)

    def _tweaks(self, entry):
        return share_code.decode(entry.code)["tweaks"]

    # ---------- actions ----------

    def _preview(self):
        entry = self.selected_entry()
        if entry is None:
            return
        from src.gui.dialogs.device_twin import show_twin
        show_twin(self._ui_parent(), self._tweaks(entry), self.device_version,
                  self.device_model, title=entry.name)

    def _import(self):
        entry = self.selected_entry()
        if entry is None:
            return
        if isinstance(entry, preset_catalog.TemplateEntry):
            self._start_download(entry)
            return
        state, existing = self.status_of(entry)
        try:
            if state == preset_catalog.UPDATE:
                # an update replaces the imported preset under its current name
                name = self.pm.import_share_code(entry.code, existing,
                                                preset_catalog.catalog_mark(entry),
                                                replace=True)
            else:
                name = self.pm.import_share_code(entry.code, entry.name,
                                                preset_catalog.catalog_mark(entry))
        except (share_code.ShareCodeError, OSError) as error:
            QMessageBox.critical(self._prompt_parent(), self._title, _error_text(error))
            return
        self.imported.append(name)
        self.refresh_installed()
        self._changed()
        if state == preset_catalog.UPDATE:
            text = _tr("“{0}” was updated. Load it again on the Presets page to use the new version.")
        else:
            text = _tr("“{0}” was saved to your presets. Load it on the Presets page to use it.")
        QMessageBox.information(self._prompt_parent(), self._title, text.format(name))

    def _start_download(self, entry):
        if self._download is not None:
            return
        if not hasattr(self, "_nam"):
            self._nam = QNetworkAccessManager(self)
        request = QNetworkRequest(QUrl(entry.url))
        request.setRawHeader(b"User-Agent", b"GoldenNugget")
        request.setTransferTimeout(60000)
        reply = self._nam.get(request)
        self._download = (reply, entry)
        reply.downloadProgress.connect(lambda received, _total: (
            received > entry.size and reply.abort()))
        reply.finished.connect(self._on_downloaded)
        self._status_text = _tr("Downloading “{0}”…").format(entry.name)
        self._status_visible = True
        self._show_selected()

    def _on_downloaded(self):
        if self._download is None:
            return
        (reply, entry), self._download = self._download, None
        data = bytes(reply.readAll())
        error, message = reply.error(), reply.errorString()
        reply.deleteLater()
        self._status_text = ""
        self._show_selected()
        if error != QNetworkReply.NetworkError.NoError:
            QMessageBox.critical(self._prompt_parent(), self._title,
                                 _tr("Could not download the template: {0}").format(message))
            return
        self.install_template(entry, data)

    def install_template(self, entry, data) -> bool:
        """Check, store and add downloaded template bytes."""
        try:
            path = preset_catalog.save_template(entry, data)
            self.add_template(path, self.device_version)
        except preset_catalog.CatalogError as error:
            QMessageBox.critical(self._prompt_parent(), self._title, _error_text(error))
            return False
        except Exception as error:  # the template loader raises several kinds
            QMessageBox.critical(self._prompt_parent(), self._title,
                                 _tr("The template could not be added: {0}").format(error))
            return False
        self.added_templates.append(path)
        self.refresh_installed()
        self._changed()
        QMessageBox.information(
            self._prompt_parent(), self._title,
            _tr("“{0}” was added to PosterBoard → Templates. Turn on the tweaks you want there, "
                "then apply.").format(entry.name))
        return True

    def _changed(self):
        if self.on_change is not None:
            self.on_change()

    def stop(self):
        """Abort downloads still running (the embedded page never calls done())."""
        for pending in (self._reply, self._download[0] if self._download else None):
            if pending is not None:
                pending.abort()
                pending.deleteLater()
        self._reply = self._download = None
        self._refresh_enabled = True

    def _open_repo(self):
        anchor = "#submitting-a-template" if self.showing_templates() else "#submitting-a-preset"
        QDesktopServices.openUrl(QUrl(preset_catalog.REPO_URL + anchor))


class _SubmitController(QObject):
    """QML-facing fields, risk verdict and actions of the submit dialog."""

    changed = Signal()

    def __init__(self, dialog, name, author, ios_version, report, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self.name_text = name or ""
        self.author_text = author or ""
        self.description_text = ""
        self.tags_text = ""
        self.ios_min_text = ios_version or ""
        self.ios_max_text = ""
        self.tested = False
        self.error_text = ""
        self.error_visible = False
        self._risk = _risk_payload(report)

    @Property(str, notify=changed)
    def nameText(self):
        return self.name_text

    @Property(str, notify=changed)
    def authorText(self):
        return self.author_text

    @Property(str, notify=changed)
    def descriptionText(self):
        return self.description_text

    @Property(str, notify=changed)
    def tagsText(self):
        return self.tags_text

    @Property(str, notify=changed)
    def iosMinText(self):
        return self.ios_min_text

    @Property(str, notify=changed)
    def iosMaxText(self):
        return self.ios_max_text

    @Property(str, notify=changed)
    def riskTitle(self):
        return self._risk[0]

    @Property(str, notify=changed)
    def riskColor(self):
        return self._risk[1]

    @Property("QVariantList", notify=changed)
    def riskFactors(self):
        return self._risk[2]

    @Property(str, notify=changed)
    def errorText(self):
        return self.error_text

    @Property(bool, notify=changed)
    def errorVisible(self):
        return self.error_visible

    def refresh_risk(self):
        self._risk = _risk_payload(self._dialog._report)
        self.changed.emit()

    def set_error(self, text):
        self.error_text = text or ""
        self.error_visible = bool(text)
        self.changed.emit()

    @Slot(str)
    def setName(self, text):
        self.name_text = text or ""

    @Slot(str)
    def setAuthor(self, text):
        self.author_text = text or ""

    @Slot(str)
    def setDescription(self, text):
        self.description_text = text or ""

    @Slot(str)
    def setTags(self, text):
        self.tags_text = text or ""

    @Slot(str)
    def setIosMin(self, text):
        self.ios_min_text = text or ""

    @Slot(str)
    def setIosMax(self, text):
        self.ios_max_text = text or ""

    @Slot(bool)
    def setTested(self, checked):
        self.tested = bool(checked)

    @Slot()
    def submit(self):
        self._dialog._submit()

    @Slot()
    def cancel(self):
        self._dialog.reject()


class SubmitPresetDialog(QmlWindow):
    """Fill in the catalog details for a saved preset, then open GitHub."""

    def __init__(self, preset_manager, preset_name, code, settings=None, device_version="",
                 device_model="", hotload=None, parent=None):
        self.pm = preset_manager
        self.code = code
        self.settings = settings
        self.submitted = None
        data = preset_manager.read_preset(preset_name) or {"tweaks": {}, "metadata": {}}
        meta = data.get("metadata", {})
        author = settings.value(AUTHOR_KEY, "", type=str) if settings is not None else ""
        ios = meta.get("ios_version", "")
        ios = ios if preset_catalog.VERSION_PATTERN.match(ios or "") else ""
        from src.controllers.risk_assessment import assess
        self._report = assess(share_code.decode(code)["tweaks"], device_version,
                              device_model, hotload=hotload)
        self._controller = _SubmitController(self, preset_name, author, ios, self._report)
        super().__init__(
            "submit_preset.qml",
            {
                "submitController": self._controller,
                "texts": self._texts(),
                "limits": preset_catalog.TEXT_LIMITS,
            },
            parent=parent,
            title=_tr("Submit to Catalog"),
            size=(660, 780),
            clear_color="bg_primary",
        )
        self.setObjectName("submitPreset")
        connect_visible_theme(self)

    def _texts(self):
        return {
            "heading": _tr("Submit to Catalog"),
            "intro": _tr(
                "Your preset is sent as a pull request to the GoldenNugget-Presets repository on "
                "GitHub (you need a free GitHub account). The team reviews it before it appears "
                "in the catalog. Templates, icon themes and wallpapers are not included."),
            "name": _tr("Name"),
            "author": _tr("Author"),
            "authorPlaceholder": _tr("Your nickname"),
            "description": _tr("Description"),
            "descriptionPlaceholder": _tr("What it changes, in a sentence or two"),
            "tags": _tr("Tags"),
            "tagsPlaceholder": _tr("battery, minimal"),
            "iosMin": _tr("Lowest iOS"),
            "iosMax": _tr("Highest iOS"),
            "iosAny": _tr("Any"),
            "tested": _tr("I tested this preset on my iPhone"),
            "testedHint": _tr(
                "Leave it off and the catalog marks the preset as not tested on a device."),
            "cancel": _tr("Cancel"),
            "openGithub": _tr("Open GitHub"),
        }

    def _retheme(self):
        self.apply_theme()
        self._controller.refresh_risk()

    def build(self):
        """(file name, file text) for the entered details; raises CatalogError."""
        c = self._controller
        return preset_catalog.submission(
            c.name_text, c.author_text, self.code,
            description=c.description_text,
            ios_min=c.ios_min_text.strip(), ios_max=c.ios_max_text.strip(),
            tags=c.tags_text.split(","), validate=self.pm._valid_import_structure,
            untested=not c.tested)

    def _submit(self):
        try:
            filename, text = self.build()
        except (preset_catalog.CatalogError, share_code.ShareCodeError) as error:
            self._controller.set_error(_error_text(error))
            return
        if self.settings is not None:
            self.settings.setValue(AUTHOR_KEY, self._controller.author_text.strip())
        url, prefilled = preset_catalog.submit_url(filename, text)
        if not prefilled:
            QGuiApplication.clipboard().setText(text)
        QDesktopServices.openUrl(QUrl.fromEncoded(url.encode("ascii")))
        self.submitted = (filename, prefilled)
        steps = _tr("In the browser, click “Propose changes”, then “Create pull request”.")
        if not prefilled:
            steps = _tr("The preset is too long to fill in automatically, so it was copied. "
                        "Paste it into the empty file on GitHub.") + "\n\n" + steps
        QMessageBox.information(self._widget_parent, self.windowTitle(), steps)
        self.accept()


def browse_catalog_flow(parent, pm, window=None):
    """Returns the names of the presets imported from the catalog."""
    version, model, hotload = _device_context(window)
    dialog = CatalogDialog(pm, version, model, hotload, parent)
    dialog.exec()
    imported = list(dialog.imported)
    if dialog.added_templates:
        refresh_template_list(window)
    dialog.deleteLater()
    return imported


def refresh_template_list(window):
    page = getattr(window, "ios_templates", None)
    if page is not None and hasattr(page, "_load_templates_list"):
        page._load_templates_list()


def submit_preset_flow(parent, pm, name, window=None) -> bool:
    try:
        code = pm.share_code(name)
    except share_code.ShareCodeError as error:
        QMessageBox.warning(parent, _tr("Submit to Catalog"), _error_text(error))
        return False
    version, model, hotload = _device_context(window)
    settings = getattr(window, "settings", None)
    # ``window.settings`` is the app's Qt-free ``src.utils.settings.Settings``
    # store; duck-type it instead of checking for QSettings.
    if settings is None or not hasattr(settings, "value"):
        settings = None
    dialog = SubmitPresetDialog(pm, name, code, settings, version, model, hotload, parent)
    accepted = dialog.exec() == 1  # QDialog.Accepted
    dialog.deleteLater()
    return accepted