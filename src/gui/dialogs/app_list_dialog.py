"""Installed-app list from a connected iPhone, for the Icon Themes page.

Queries the device's InstallationProxy for every installed app and shows it
in a searchable QML picker so a bundle id never has to be hand-typed. Two ways
to use the result:

  * pick an app -> the page opens the "Add Icon Theme" dialog pre-filled
    with that app's bundle id + display name;
  * "Export JSON..." -> writes the whole list
    ``[{bundle_id, display_name, version}]`` to a file the user chooses.

All device I/O runs on a background ``QThread`` so the UI stays responsive
while the lockdown service is queried. The view is
``src/gui/qml/app_list_dialog.qml`` hosted in a ``QDialog`` through a
``QQuickWidget``; this module keeps every decision and the data model.
"""
# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.


from __future__ import annotations

import asyncio
import hashlib
import json
import os
import time

from PySide6.QtCore import (
    Property,
    QAbstractListModel,
    QCoreApplication,
    QModelIndex,
    QObject,
    QSize,
    QSortFilterProxyModel,
    Qt,
    QThread,
    Signal,
    Slot,
)
from PySide6.QtGui import QColor, QImage
from PySide6.QtQuick import QQuickImageProvider
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtWidgets import QDialog, QFileDialog, QMessageBox, QVBoxLayout

from src.gui.ios.icon_themes_qml import qml_url, theme_palette
from src.gui.theme import ColorThemeManager
from src.utils.paths import cache_dir
from src.utils.thread_affinity import pin_backend_thread


def _tr(text: str) -> str:
    return QCoreApplication.translate("Nugget", text)


class FetchAppsThread(QThread):
    """Pull the installed-app list from the device on a background thread."""

    done = Signal(object)   # list[dict] sorted by display name
    failed = Signal(str)
    icon_ready = Signal(str, bytes)

    def __init__(self, udid: str, parent=None):
        super().__init__(parent)
        self.udid = udid

    def run(self):
        pin_backend_thread()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            apps = loop.run_until_complete(self._fetch())
            self.done.emit(apps)
            loop.run_until_complete(self._fetch_icons(apps))
        except Exception as e:
            self.failed.emit(str(e))
        finally:
            try:
                loop.close()
            except Exception:
                pass

    async def _fetch(self) -> list[dict]:
        from simpleidevice.services.installation_proxy import InstallationProxyService
        from src.devicemanagement.session import lockdown_session
        async with lockdown_session(self.udid) as lockdown:
            async with InstallationProxyService(lockdown=lockdown) as ip:
                raw = await ip.get_apps(application_type="Any", calculate_sizes=False)
        apps = []
        for bundle_id, info in (raw or {}).items():
            if not bundle_id:
                continue
            name = (info.get("CFBundleDisplayName")
                    or info.get("CFBundleName") or bundle_id)
            apps.append({
                "bundle_id": bundle_id,
                "display_name": name,
                "version": info.get("CFBundleVersion", ""),
            })
        apps.sort(key=lambda a: a["display_name"].lower())
        return apps

    async def _fetch_icons(self, apps):
        from contextlib import AsyncExitStack

        from simpleidevice.services.springboard import SpringBoardServicesService
        from src.devicemanagement.session import lockdown_session
        cache = cache_dir() / "AppIcons" / hashlib.sha256(self.udid.encode()).hexdigest()
        try:
            cache.mkdir(parents=True, exist_ok=True)
        except OSError:
            cache = None
        pending = []
        for app in apps:
            key = f"{app['bundle_id']}:{app.get('version', '')}"
            path = cache / (hashlib.sha256(key.encode()).hexdigest() + '.png') if cache else None
            try:
                st = path.stat() if path is not None else None
                if st is not None and 0 < st.st_size <= 1024 * 1024 and time.time() - st.st_mtime < 86400:
                    data = path.read_bytes()
                    if data.startswith(b'\x89PNG\r\n\x1a\n'):
                        self.icon_ready.emit(app['bundle_id'], data)
                        continue
            except OSError:
                pass
            pending.append((app, path))
        if not pending or self.isInterruptionRequested():
            return
        try:
            async with lockdown_session(self.udid) as lockdown, AsyncExitStack() as stack:
                services = [await stack.enter_async_context(SpringBoardServicesService(lockdown))]
                if len(pending) > 12:
                    try:
                        services.append(await stack.enter_async_context(SpringBoardServicesService(lockdown)))
                    except Exception:
                        pass  # Devices limiting service count still work sequentially.
                queue = iter(pending)
                async def fetch(service):
                    for app, path in queue:
                        if self.isInterruptionRequested():
                            return
                        try:
                            data = await asyncio.wait_for(service.get_icon_pngdata(app['bundle_id']), 5)
                        except Exception:
                            continue
                        if data:
                            self.icon_ready.emit(app['bundle_id'], data)
                            try:
                                # Atomic cache writes: another dialog may use the same key.
                                from src.utils.payload import install_payload
                                if path is not None:
                                    install_payload(data, path)
                            except OSError:
                                pass
                await asyncio.gather(*(fetch(service) for service in services))
        except Exception:
            return


class AppListModel(QAbstractListModel):
    """One row per installed app; icons arrive later from the fetch thread."""

    BUNDLE = Qt.ItemDataRole.UserRole + 1
    NAME = Qt.ItemDataRole.UserRole + 2
    VERSION = Qt.ItemDataRole.UserRole + 3
    HAS_ICON = Qt.ItemDataRole.UserRole + 4

    _ROLES = {
        int(BUNDLE): b"bundleId",
        int(NAME): b"displayName",
        int(VERSION): b"version",
        int(HAS_ICON): b"hasIcon",
    }

    def __init__(self, parent=None):
        super().__init__(parent)
        self._apps: list[dict] = []
        self._icons: dict[str, bytes] = {}

    def roleNames(self):
        return self._ROLES

    def rowCount(self, parent=QModelIndex()):
        if parent.isValid():
            return 0
        return len(self._apps)

    def data(self, index, role=Qt.ItemDataRole.DisplayRole):
        if not index.isValid() or not 0 <= index.row() < len(self._apps):
            return None
        app = self._apps[index.row()]
        if role == self.BUNDLE:
            return app["bundle_id"]
        if role == self.NAME:
            return app["display_name"]
        if role == self.VERSION:
            return app.get("version", "")
        if role == self.HAS_ICON:
            return app["bundle_id"] in self._icons
        return None

    # ---------- filling ----------

    def apps(self) -> list[dict]:
        return list(self._apps)

    def app_at(self, row: int):
        if 0 <= row < len(self._apps):
            return self._apps[row]
        return None

    def icon_data(self, bundle_id: str) -> bytes | None:
        return self._icons.get(bundle_id)

    def set_apps(self, apps) -> None:
        self.beginResetModel()
        self._apps = list(apps)
        self._icons = {
            app["bundle_id"]: app["icon_data"]
            for app in self._apps if app.get("icon_data")
        }
        self.endResetModel()

    def set_icon(self, bundle_id: str, data: bytes) -> None:
        self._icons[bundle_id] = data
        for row, app in enumerate(self._apps):
            if app["bundle_id"] != bundle_id:
                continue
            app["icon_data"] = data
            index = self.index(row, 0)
            self.dataChanged.emit(index, index, [int(self.HAS_ICON)])
            break


class AppFilterProxy(QSortFilterProxyModel):
    """Case-insensitive filter over display name + bundle id."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._needle = ""

    def set_filter_text(self, text: str) -> None:
        needle = text.strip().casefold()
        if needle == self._needle:
            return
        self._needle = needle
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        if not self._needle:
            return True
        model = self.sourceModel()
        index = model.index(row, 0, parent)
        haystack = (
            f"{model.data(index, AppListModel.NAME)} "
            f"{model.data(index, AppListModel.BUNDLE)}").casefold()
        return self._needle in haystack


class AppIconProvider(QQuickImageProvider):
    """App icon PNGs (``image://appicon/<bundle id>``) as QImage.

    ``requestImage`` may run on Qt's pixmap reader thread, so this only does
    QImage work.
    """

    def __init__(self, model: AppListModel):
        super().__init__(QQuickImageProvider.Image)
        self._model = model

    def requestImage(self, image_id, size, requested_size=None):
        bundle_id = str(image_id).split("?")[0]
        data = self._model.icon_data(bundle_id)
        image = QImage.fromData(data) if data else QImage()
        if image.isNull():
            image = QImage(1, 1, QImage.Format.Format_ARGB32)
            image.fill(Qt.GlobalColor.transparent)
        if isinstance(size, QSize):
            size.setWidth(image.width())
            size.setHeight(image.height())
        return image


class AppListController(QObject):
    """QML-facing state and actions of the Apps on iPhone dialog."""

    statusChanged = Signal()
    filterVisibleChanged = Signal()
    canExportChanged = Signal()

    def __init__(self, dialog, model: AppListModel,
                 proxy: AppFilterProxy, parent=None):
        super().__init__(parent)
        self._dialog = dialog
        self._model = model
        self._proxy = proxy
        self._status = _tr("Loading installed apps...")
        self._filter_visible = False
        self._can_export = False

    # ---------- properties ----------

    @Property(str, notify=statusChanged)
    def statusText(self):
        return self._status

    @Property(bool, notify=filterVisibleChanged)
    def filterVisible(self):
        return self._filter_visible

    @Property(bool, notify=canExportChanged)
    def canExport(self):
        return self._can_export

    def _set_status(self, text: str) -> None:
        self._status = text
        self.statusChanged.emit()

    # ---------- thread callbacks ----------

    def on_done(self, apps) -> None:
        self._model.set_apps(apps)
        self._set_status(_tr("{0} apps installed on the iPhone.").format(len(apps)))
        self._filter_visible = True
        self.filterVisibleChanged.emit()
        self._can_export = bool(apps)
        self.canExportChanged.emit()

    def on_failed(self, error: str) -> None:
        self._set_status(_tr("Could not read the app list.\n\n{0}").format(error))

    def on_icon(self, bundle_id: str, data: bytes) -> None:
        self._model.set_icon(bundle_id, data)

    def set_no_device(self) -> None:
        self._set_status(_tr(
            "No iPhone connected. Connect and unlock the device, then try again."))

    # ---------- actions from QML ----------

    @Slot(str)
    def setFilter(self, text: str) -> None:
        self._proxy.set_filter_text(text)

    @Slot()
    def exportJson(self) -> None:
        self._dialog._export_json()

    @Slot(int)
    def addRow(self, row: int) -> None:
        if row < 0:
            return
        source = self._proxy.mapToSource(self._proxy.index(row, 0))
        app = self._model.app_at(source.row())
        if app is None:
            return
        self._dialog._selected = app
        self._dialog.accept()

    @Slot()
    def closeDialog(self) -> None:
        self._dialog.reject()

    def set_status(self, text: str) -> None:
        self._set_status(text)


class AppListExportDialog(QDialog):
    """Searchable picker of the apps installed on the connected iPhone.

    ``selected_app()`` returns the app picked (or double-clicked), so the page
    can open a prefilled Add Icon Theme dialog.
    """

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setWindowTitle(_tr("Apps on iPhone"))
        self.setModal(True)
        self.resize(640, 660)
        self._thread = None
        self._selected: dict | None = None

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._model = AppListModel(self)
        self._proxy = AppFilterProxy(self)
        self._proxy.setSourceModel(self._model)

        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        self._quick.setClearColor(
            QColor(ColorThemeManager.instance().colors.bg_elevated))
        layout.addWidget(self._quick)

        self._controller = AppListController(
            self, self._model, self._proxy, parent=self._quick)

        context = self._quick.engine().rootContext()
        self._quick.engine().addImageProvider("appicon",
                                             AppIconProvider(self._model))
        context.setContextProperty("appListModel", self._proxy)
        context.setContextProperty("appListController", self._controller)
        context.setContextProperty("themePalette", theme_palette())
        context.setContextProperty("titleText", _tr("Apps on iPhone"))
        context.setContextProperty("filterPlaceholder",
                                   _tr("Filter by name or bundle id..."))
        context.setContextProperty("exportText", _tr("Export JSON..."))
        context.setContextProperty("addText", _tr("Add Icon for Selected"))
        context.setContextProperty("closeText", _tr("Close"))
        self._quick.setSource(qml_url("app_list_dialog.qml"))

        ColorThemeManager.instance().theme_changed.connect(self._retheme)
        self._start_fetch()

    def _start_fetch(self):
        udid = None
        try:
            udid = self.window.device_manager.get_current_device_udid()
        except Exception:
            udid = None
        if not udid:
            self._controller.set_no_device()
            return
        self._thread = FetchAppsThread(udid, parent=QCoreApplication.instance())
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._fetch_finished)
        self._thread.icon_ready.connect(self._controller.on_icon)
        self._thread.done.connect(self._controller.on_done)
        self._thread.failed.connect(self._controller.on_failed)
        self._thread.start()

    def _fetch_finished(self):
        self._thread = None

    def selected_app(self) -> dict | None:
        return self._selected

    def _export_json(self):
        default_name = "installed_apps.json"
        path, _ = QFileDialog.getSaveFileName(
            self,
            _tr("Export App List"),
            os.path.join(os.path.expanduser("~"), default_name),
            "JSON files (*.json)")
        if not path:
            return
        payload = [
            {
                "bundle_id": app["bundle_id"],
                "display_name": app["display_name"],
                "version": app["version"],
            }
            for app in self._model.apps()
        ]
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(payload, f, ensure_ascii=False, indent=2)
        except OSError as e:
            QMessageBox.warning(
                self, _tr("Warning"),
                _tr("Could not write the file:\n{0}").format(e))
            return
        self._controller.set_status(
            _tr("Exported {0} apps to:\n{1}").format(len(payload), path))

    def done(self, result):
        if self._thread is not None and self._thread.isRunning():
            self._thread.requestInterruption()
        super().done(result)

    def _retheme(self):
        if self._quick is None:
            return
        self._quick.engine().rootContext().setContextProperty(
            "themePalette", theme_palette())
        self._quick.setClearColor(
            QColor(ColorThemeManager.instance().colors.bg_elevated))
