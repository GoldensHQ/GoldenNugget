"""GoldenNugget Mobile helper — install and pairing delivery.

The dialog drives the steps the mobile app needs from a desktop host (the
device is already paired with GoldenNugget, which is exactly the record
``com.awesomenull.goldennugget``'s minimuxer wants):

  1. **Pairing** — one button, **Send Remote Pairing**. Pair-setup runs on the
     already-trusted lockdown link
     (``com.apple.dt.remotepairingdeviced.lockdown``), so it is promptless —
     no PIN, no Wi-Fi pairing, no Paired Macs screen — and the resulting
     ``identifier``/``private_key``/``public_key`` record is mailed into the
     app's ``Documents/pairingfile.mobiledevicepairing``. That is the transport
     the app needs on iOS 26.4+; the lockdown record it replaced cannot serve
     it.

Direct InstallationProxy installs (``Download && Install``, ``Install from
.ipa``) remain for **already-signed** packages; without an Apple ID session
they are the only option, and a dev-signed install on iOS 16+ still needs
Developer Mode enabled on the device.

Device I/O rides background QThreads (one at a time); the IPA download rides
Qt event-loop objects (QNetworkAccessManager). The mobile app reads the
pairing file **at launch** — send it while the app is closed, then reopen it.
"""

from __future__ import annotations

import asyncio
import json
import os
import re
import shutil
import tempfile
from pathlib import Path

from PySide6.QtCore import (
    QCoreApplication,
    QObject,
    Property,
    Qt,
    QThread,
    QUrl,
    Signal,
    Slot,
)
from PySide6.QtQuickWidgets import QQuickWidget
from PySide6.QtQml import QQmlContext
from PySide6.QtNetwork import QNetworkAccessManager, QNetworkReply, QNetworkRequest
from PySide6.QtWidgets import (
    QDialog,
    QWidget,
    QFileDialog,
    QInputDialog,
    QLabel,
    QLineEdit,
    QMessageBox,
    QProgressDialog,
    QVBoxLayout,
)

from src.devicemanagement import mobile_helper as mh
from src.exceptions.nugget_exception import NuggetException
from src.gui.dialogs.confirmation import ask_confirmation
from src.gui.theme import ColorThemeManager, t
from src.utils.paths import app_data_dir

from src.utils.thread_affinity import pin_backend_thread


class _MobileHelperThread(QThread):
    """One device action per thread: ``install``, ``remote_pair``, ``send`` or
    ``save``.

    The pattern lives on from FetchAppsThread: a fresh asyncio loop per run,
    all lockdown work through ``lockdown_session``, signals back to the dialog.
    """

    progress = Signal(float)    # 0.0 – 100.0, install percentage
    done = Signal(object)       # an info dict describing the outcome
    failed = Signal(str)

    def __init__(self, udid: str, action: str, payload: dict, parent=None):
        super().__init__(parent)
        self.udid = udid
        self.action = action
        self.payload = payload

    def run(self):
        pin_backend_thread()
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result = loop.run_until_complete(self._run())
            self.done.emit(result)
        except Exception as e:
            self.failed.emit(str(e))
        finally:
            try:
                loop.close()
            except Exception:
                pass

    async def _run(self) -> dict:
        if self.action == "install":
            ipa_path = self.payload["ipa_path"]
            await mh.install_ipa(
                self.udid, ipa_path, progress=lambda p, *_: self.progress.emit(float(p)))
            return {"action": "install", "ipa": os.path.basename(ipa_path)}

        if self.action == "remote_pair":
            # Lockdown pairing record (simpleidevice-backed): the host's stored
            # record, completed with the device's UDID/WiFi MAC.
            xml = await mh.export_pairing_file(
                self.udid, self.payload["dest_path"])
            # Deliver from this thread: the done-signal handler must not start
            # another thread (the finished handler would clear it).
            return await self._deliver(xml)

        raise NuggetException(f"Unknown GoldenNugget Mobile action: {self.action}")

    async def _deliver(self, xml: bytes) -> dict:
        """Write a pairing record into the app's container, or report it missing."""
        try:
            installed = await mh.is_mobile_app_installed(self.udid)
            if installed is None:
                return {"action": "send", "sent": False, "xml": xml}
            status = await mh.send_pairing_to_app(
                self.udid, xml, bundle_id=installed["bundle_id"])
        except NuggetException as e:
            if "not installed" in str(e).lower():
                return {"action": "send", "sent": False, "xml": xml}
            raise
        return {"action": "send", "sent": True, "xml": xml,
                "kept_existing": status == "kept",
                "app": installed["display_name"], "version": installed["version"]}


class _MobileHelperController(QObject):
    """QML-facing controller for the mobile helper page.

    Thin adapter over :class:`IOSMobileHelperPage`: it owns the two pieces of
    UI state QML binds to (``statusText`` and ``busy``) and forwards button
    clicks to the page's existing action methods.
    """

    statusTextChanged = Signal(str)
    busyChanged = Signal(bool)

    def __init__(self, page, parent=None):
        super().__init__(parent)
        self._page = page
        self._status_text = ""
        self._busy = False

    # --- properties ---
    def get_status_text(self):
        return self._status_text

    def set_status_text(self, v):
        if v != self._status_text:
            self._status_text = v
            self.statusTextChanged.emit(v)

    statusText = Property(str, get_status_text, set_status_text, notify=statusTextChanged)

    def get_busy(self):
        return self._busy

    def set_busy(self, v):
        if v != self._busy:
            self._busy = v
            self.busyChanged.emit(v)

    busy = Property(bool, get_busy, set_busy, notify=busyChanged)

    # --- slots ---
    @Slot()
    def downloadDirect(self):
        self._page._download_direct()

    @Slot()
    def installFromFile(self):
        self._page._install_from_file()

    @Slot()
    def pairRemote(self):
        self._page._pair_remote()

    @Slot()
    def closeDialog(self):
        self._page.window._go_back()


class IOSMobileHelperPage(QWidget):
    """Install and pairing delivery."""

    _PROGRESS_RE = re.compile(r"PROGRESS (\d{1,3})")
    _STAGE_RE = re.compile(r"STAGE (\w+)")

    def __init__(self, window, parent=None):
        super().__init__(parent)
        self.window = window
        self.setWindowTitle(QCoreApplication.translate("Nugget", "GoldenNugget Mobile Helper"))
        self.resize(560, 480)

        self._thread = None
        self._nam = QNetworkAccessManager(self)
        self._release_reply = None
        self._ipa_reply = None
        self._ipa_file = None
        self._ipa_response_size = 0
        self._pending_ipa_path = None
        self._download_progress = None
        self._install_progress = None
        self._download_intent = "direct"    # what happens when the download lands
        self._eng_mode = None               # install | build
        self._eng_out = ""
        self._eng_buf = ""                  # not-yet-consumed protocol bytes
        self._eng_password = None           # in memory only, never persisted
        self._eng_prompt_active = False     # a modal prompt is open over the stream
        self._eng_result_error = None       # text from the last RESULT ERROR line

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self._quick = QQuickWidget(self)
        self._quick.setResizeMode(QQuickWidget.ResizeMode.SizeRootObjectToView)
        from PySide6.QtGui import QColor
        self._quick.setClearColor(QColor(ColorThemeManager.instance().colors.bg_elevated))
        layout.addWidget(self._quick)

        self._controller = _MobileHelperController(self, parent=self._quick)

        ctx = self._quick.rootContext()
        c = ColorThemeManager.instance().colors
        self._apply_theme_context(ctx, c)
        ctx.setContextProperty("controller", self._controller)

        import os
        qml_path = os.path.abspath(os.path.join(
            os.path.dirname(__file__), "..", "qml", "mobile_helper.qml"))
        self._quick.setSource(QUrl.fromLocalFile(qml_path))

        ColorThemeManager.instance().theme_changed.connect(self._retheme)

        self.resize(560, 480)

    # --- helpers ---

    def _report(self, text: str):
        self._controller.set_status_text(text)

    def _udid(self) -> str | None:
        try:
            return self.window.device_manager.get_current_device_udid()
        except Exception:
            return None

    def _require_device(self) -> str | None:
        udid = self._udid()
        if not udid:
            self._report(QCoreApplication.translate(
                "Nugget", "No iPhone connected. Connect and unlock the device, "
                "then try again."))
            return None
        return udid

    def _action_buttons(self) -> tuple:
        """Every action button, so one busy state disables them all."""
        return ()

    def _set_busy(self, busy: bool):
        self._controller.set_busy(busy)

    def _start_thread(self, action: str, payload: dict):
        udid = self._require_device()
        if udid is None:
            return
        if self._thread is not None and self._thread.isRunning():
            return
        self._thread = _MobileHelperThread(udid, action, payload, parent=QCoreApplication.instance())
        self._thread.finished.connect(self._thread.deleteLater)
        self._thread.finished.connect(self._on_thread_finished)
        self._thread.progress.connect(self._on_install_progress)
        self._thread.done.connect(self._on_thread_done)
        self._thread.failed.connect(self._on_thread_failed)
        self._set_busy(True)
        self._thread.start()

    def _on_thread_finished(self):
        self._thread = None
        self._set_busy(False)
        self._install_progress = self._dismiss(self._install_progress)
        if self._pending_ipa_path is not None:
            # The direct-install pass has read its bytes; the temp IPA can go.
            self._cleanup_download(self._pending_ipa_path)
            self._pending_ipa_path = None

    def _make_busy_dialog(self, label: str, title: str, cancelable: bool = False):
        dialog = QProgressDialog(label, None, 0, 100, self)
        dialog.setWindowTitle(title)
        dialog.setWindowModality(Qt.WindowModal)
        dialog.setMinimumDuration(0)
        if not cancelable:
            dialog.setCancelButton(None)
            dialog.setRange(0, 0)
        dialog.setValue(0)
        return dialog

    # --- latest-release download ---

    def _download_direct(self):
        self._download_latest(intent="direct")

    def _download_latest(self, intent: str):
        if not self._require_device():
            return
        if self._release_reply is not None or self._ipa_reply is not None:
            return
        self._download_intent = intent
        self._set_busy(True)
        self._report(QCoreApplication.translate(
            "Nugget", "Checking the latest GoldenNugget Mobile release…"))
        request = QNetworkRequest(QUrl(mh.LATEST_RELEASE_API))
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, "GoldenNugget")
        self._release_reply = self._nam.get(request)
        self._release_reply.finished.connect(self._on_release_json)

    def _on_release_json(self):
        reply, self._release_reply = self._release_reply, None
        if reply is None:
            return
        data = bytes(reply.readAll())
        err = reply.error()
        reply.deleteLater()
        if err != QNetworkReply.NetworkError.NoError or not data:
            self._set_busy(False)
            self._report(QCoreApplication.translate(
                "Nugget",
                "Could not reach GitHub. Check your internet connection and "
                "try again, or install from a local .ipa file."))
            return
        try:
            release = json.loads(data)
            assets = [a for a in release.get("assets", [])
                      if a.get("name", "").lower().endswith(".ipa")]
        except (ValueError, TypeError):
            assets = []
        if not assets:
            self._set_busy(False)
            self._report(QCoreApplication.translate(
                "Nugget", "No .ipa found in the latest release."))
            return
        asset = assets[0]
        version = release.get("tag_name", "")
        if not self._confirm_download(asset, version):
            self._set_busy(False)
            return
        self._download_asset(asset)

    def _confirm_download(self, asset: dict, version: str) -> bool:
        mb_size = (asset.get("size", 0) or 0) // 1_000_000
        message = QCoreApplication.translate(
            "Nugget",
            "Release {0} — {1} ({2} MB) will be downloaded from GitHub "
            "and installed on the iPhone.").format(
                version, asset.get("name", "GoldenNuggetMobile.ipa"), mb_size)
        return ask_confirmation(self,
                                QCoreApplication.translate("Nugget", "Download GoldenNugget Mobile?"),
                                message,
                                confirm_text=QCoreApplication.translate("Nugget", "Download"))

    def _download_asset(self, asset: dict):
        self._ipa_file = tempfile.NamedTemporaryFile(
            prefix="goldennugget_mobile_", suffix=".ipa", delete=False)
        self._ipa_response_size = asset.get("size", 0) or 0
        self._download_progress = QProgressDialog(
            QCoreApplication.translate("Nugget", "Downloading…"),
            None, 0, max(1, self._ipa_response_size), self)
        self._download_progress.setWindowTitle(QCoreApplication.translate(
            "Nugget", "Downloading {0}").format(asset.get("name", "GoldenNuggetMobile.ipa")))
        self._download_progress.setCancelButton(None)
        self._download_progress.setWindowModality(Qt.WindowModal)
        self._download_progress.setMinimumDuration(0)
        self._download_progress.setValue(0)
        request = QNetworkRequest(QUrl(asset["browser_download_url"]))
        request.setHeader(QNetworkRequest.KnownHeaders.UserAgentHeader, "GoldenNugget")
        self._ipa_reply = self._nam.get(request)
        self._ipa_reply.readyRead.connect(self._drain_ipa_download)
        self._ipa_reply.downloadProgress.connect(self._on_download_progress)
        self._ipa_reply.finished.connect(self._on_ipa_download)

    def _drain_ipa_download(self):
        if self._ipa_reply is None or self._ipa_file is None:
            return
        try:
            self._ipa_file.write(bytes(self._ipa_reply.readAll()))
        except OSError as e:
            self._ipa_reply.abort()
            self._ipa_file = None
            self._report(QCoreApplication.translate("Nugget", "Download failed: {0}").format(e))

    def _on_ipa_download(self):
        reply, self._ipa_reply = self._ipa_reply, None
        if reply is None:
            return
        err = reply.error()
        reply.deleteLater()
        output, self._ipa_file = self._ipa_file, None
        path = output.name if output is not None else ""
        if output is not None:
            try:
                output.close()
            except OSError:
                pass
        self._download_progress = self._dismiss(self._download_progress)
        if output is None or err != QNetworkReply.NetworkError.NoError:
            self._cleanup_download(path)
            self._set_busy(False)
            self._report(QCoreApplication.translate(
                "Nugget", "Download failed. Try again, or install from a local .ipa file."))
            return
        downloaded = 0
        if os.path.isfile(path):
            downloaded = os.path.getsize(path)
        if self._ipa_response_size and downloaded != self._ipa_response_size:
            self._cleanup_download(path)
            self._set_busy(False)
            self._report(QCoreApplication.translate(
                "Nugget", "The download is incomplete ({0} of {1} bytes).").format(
                    downloaded, self._ipa_response_size))
            return
        self._report(QCoreApplication.translate(
            "Nugget", "Downloaded — installing on the iPhone…"))
        self._pending_ipa_path = path
        method = self._prompt_sign_method()
        if method == "apple":
            signed = self._sign_ipa_with_apple_id(path)
            if not signed:
                self._set_busy(False)
                return
            path = signed
        elif method == "zsign":
            signed = self._sign_ipa_with_zsign(path)
            if not signed:
                self._set_busy(False)
                return
            path = signed
        self._start_install(path)

    # --- direct install (already-signed IPA) ---

    def _install_from_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            QCoreApplication.translate("Nugget", "Choose the GoldenNugget Mobile .ipa"),
            os.path.expanduser("~"),
            "iOS app (*.ipa)")
        if not path:
            return
        method = self._prompt_sign_method()
        if method == "apple":
            signed = self._sign_ipa_with_apple_id(path)
            if not signed:
                return
            path = signed
        elif method == "zsign":
            signed = self._sign_ipa_with_zsign(path)
            if not signed:
                return
            path = signed
        self._start_install(path)

    def _prompt_sign_method(self) -> str | None:
        box = QMessageBox(self)
        box.setWindowTitle(QCoreApplication.translate("Nugget", "Sign this .ipa?"))
        box.setText(QCoreApplication.translate(
            "Nugget",
            "Sign this .ipa with a certificate before installing?\n\n"
            "Apple ID — sign automatically with a free developer account.\n"
            "zsign — sign manually with a certificate, key and profile.\n"
            "Cancel — install it as-is (only works if already signed)."))
        apple_btn = box.addButton(
            QCoreApplication.translate("Nugget", "Apple ID"),
            QMessageBox.ButtonRole.AcceptRole)
        zsign_btn = box.addButton(
            QCoreApplication.translate("Nugget", "zsign"),
            QMessageBox.ButtonRole.AcceptRole)
        cancel_btn = box.addButton(
            QCoreApplication.translate("Nugget", "Cancel"),
            QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is apple_btn:
            return "apple"
        if clicked is zsign_btn:
            return "zsign"
        return None

    def _two_factor_prompt(self, request) -> str | None:
        if getattr(request, "is_sms", False):
            code, ok = QInputDialog.getText(
                self, QCoreApplication.translate("Nugget", "Apple ID 2FA"),
                QCoreApplication.translate("Nugget", "Enter the SMS code:"),
                QLineEdit.Normal, "")
        else:
            code, ok = QInputDialog.getText(
                self, QCoreApplication.translate("Nugget", "Apple ID 2FA"),
                QCoreApplication.translate("Nugget", "Enter the code sent to your trusted devices:"),
                QLineEdit.Normal, "")
        if not ok:
            return None
        code = code.strip()
        return code or None

    def _sign_ipa_with_apple_id(self, ipa_path: str) -> str | None:
        email, ok = QInputDialog.getText(
            self, QCoreApplication.translate("Nugget", "Apple ID"),
            QCoreApplication.translate("Nugget", "Apple ID email:"),
            QLineEdit.Normal, "")
        if not ok or not email.strip():
            return None
        email = email.strip()

        password = None
        # Try the system keyring first (simpleidevice provides the backend).
        try:
            from simpleidevice import keyring as _keyring
            if _keyring.available():
                try:
                    stored = _keyring.get_secret(email, default=None)
                except Exception:  # noqa: BLE001
                    stored = None
                if stored:
                    box = QMessageBox(self)
                    box.setWindowTitle(QCoreApplication.translate("Nugget", "Apple ID"))
                    box.setText(QCoreApplication.translate(
                        "Nugget",
                        "A password for {0} is stored in the system keychain. "
                        "Use it?\n\nChoose No to enter a different password.".format(email)))
                    yes_btn = box.addButton(
                        QCoreApplication.translate("Nugget", "Yes"),
                        QMessageBox.ButtonRole.AcceptRole)
                    no_btn = box.addButton(
                        QCoreApplication.translate("Nugget", "No"),
                        QMessageBox.ButtonRole.RejectRole)
                    box.exec()
                    if box.clickedButton() is yes_btn:
                        password = stored
        except Exception:  # noqa: BLE001
            password = None

        if password is None:
            pwd, ok = QInputDialog.getText(
                self, QCoreApplication.translate("Nugget", "Apple ID"),
                QCoreApplication.translate("Nugget", "Password:"),
                QLineEdit.Password, "")
            if not ok or not pwd:
                return None
            password = pwd
            # Offer to store the freshly entered password in the keychain.
            try:
                from simpleidevice import keyring as _keyring
                if _keyring.available():
                    save = QMessageBox.question(
                        self,
                        QCoreApplication.translate("Nugget", "Save password?"),
                        QCoreApplication.translate(
                            "Nugget",
                            "Store this password in the system keychain so you "
                            "do not have to type it again?"),
                        QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
                        QMessageBox.StandardButton.No)
                    if save == QMessageBox.StandardButton.Yes:
                        try:
                            _keyring.set_secret(email, password)
                        except Exception:  # noqa: BLE001
                            pass
            except Exception:  # noqa: BLE001
                pass

        udid = self._udid()
        try:
            signed = mh.sign_ipa_with_apple_id(
                ipa_path, email, password, udid,
                two_factor=self._two_factor_prompt)
            return signed
        except Exception as exc:  # noqa: BLE001
            QMessageBox.critical(
                self, QCoreApplication.translate("Nugget", "Apple ID signing failed"),
                str(exc))
            return None

    def _sign_ipa_with_zsign(self, ipa_path: str) -> str | None:
        zsign = mh.find_zsign()
        if not zsign:
            QMessageBox.warning(
                self, QCoreApplication.translate("Nugget", "zsign not found"),
                QCoreApplication.translate(
                    "Nugget",
                    "zsign binary was not found. Install it or set the path "
                    "in settings."))
            return None
        cert, _ = QFileDialog.getOpenFileName(
            self, QCoreApplication.translate("Nugget", "Choose certificate (.p12/.pem)"),
            os.path.expanduser("~"), "Certificate (*.p12 *.pem *.cer)")
        if not cert:
            return None
        key, _ = QFileDialog.getOpenFileName(
            self, QCoreApplication.translate("Nugget", "Choose private key"),
            os.path.expanduser("~"), "Private key (*.key *.pem)")
        if not key:
            return None
        prov, _ = QFileDialog.getOpenFileName(
            self, QCoreApplication.translate("Nugget", "Choose provisioning profile"),
            os.path.expanduser("~"), "Provisioning profile (*.mobileprovision)")
        if not prov:
            return None
        password, ok = QInputDialog.getText(
            self, QCoreApplication.translate("Nugget", "Certificate password"),
            QCoreApplication.translate("Nugget", "Password for the certificate (leave empty if none):"),
            QLineEdit.EchoMode.Password)
        if not ok:
            return None
        out_path = os.path.join(tempfile.gettempdir(),
                                "gn-signed-" + os.path.basename(ipa_path))
        try:
            asyncio.run(mh.sign_ipa(
                ipa_path, out_path, cert_file=cert, pkey_file=key,
                prov_file=prov, password=password or None))
        except Exception as exc:
            QMessageBox.critical(
                self, QCoreApplication.translate("Nugget", "Signing failed"),
                str(exc))
            return None
        return out_path

    def _start_install(self, ipa_path: str):
        self._install_progress = QProgressDialog(
            QCoreApplication.translate("Nugget", "Installing GoldenNugget Mobile…"),
            None, 0, 100, self)
        self._install_progress.setWindowTitle(QCoreApplication.translate(
            "Nugget", "Installing"))
        self._install_progress.setWindowModality(Qt.WindowModal)
        self._install_progress.setMinimumDuration(0)
        self._install_progress.setValue(0)
        self._report(QCoreApplication.translate(
            "Nugget", "Installing on the iPhone… If the phone shows the "
            "Trust dialog, tap Trust."))
        self._start_thread("install", {"ipa_path": ipa_path})

    def _on_install_progress(self, percent: float):
        dialog = self._install_progress
        if dialog is None:
            return
        dialog.setRange(0, 100)
        dialog.setValue(int(max(0.0, min(100.0, percent))))
        dialog.setLabelText(QCoreApplication.translate(
            "Nugget", "Installing on the iPhone — {0}%").format(int(percent)))

    def _on_download_progress(self, received: int, total: int):
        dialog = self._download_progress
        if dialog is None:
            return
        if total > 0:
            dialog.setRange(0, total)
            dialog.setValue(received)
            dialog.setLabelText(QCoreApplication.translate(
                "Nugget", "Downloading… {0} of {1} MB").format(
                    received // 1_000_000, max(total, received) // 1_000_000))
        else:
            dialog.setLabelText(QCoreApplication.translate(
                "Nugget", "Downloading… {0} MB").format(received // 1_000_000))

    def _cleanup_download(self, path: str):
        try:
            os.remove(path)
        except (FileNotFoundError, OSError):
            pass

    def _dismiss(self, dialog):
        if dialog is not None:
            try:
                dialog.reset()
                dialog.deleteLater()
            except RuntimeError:
                pass
        return None

    # --- pairing file ---

    def _remote_pairing_cache_path(self, udid: str) -> Path:
        return app_data_dir() / "remote-pairing" / f"{udid}.mobiledevicepairing"

    def _pair_remote(self):
        """Pair over the lockdown link and send the record to the app.

        Promptless by design: pair-setup rides the lockdown transport that is
        already trusted, so nothing has to be tapped on the phone, no code is
        shown and no Wi-Fi pairing is involved. The record is the one the app
        needs on iOS 26.4+.
        """
        udid = self._require_device()
        if udid is None:
            return
        self._report(QCoreApplication.translate(
            "Nugget", "Pairing over the USB/network connection… This takes a "
            "few seconds and needs nothing on the phone."))
        self._start_thread("remote_pair", {
            "dest_path": str(self._remote_pairing_cache_path(udid))})

    # --- thread outcomes ---

    def _on_thread_done(self, result: dict):
        action = result.get("action")
        if action == "install":
            self._report(QCoreApplication.translate(
                "Nugget",
                "{0} installed. Now tap Send Remote Pairing.").format(
                    result.get("ipa", "GoldenNugget Mobile")))
            return
        # action == "send"
        if result.get("sent") and result.get("kept_existing"):
            self._report(QCoreApplication.translate(
                "Nugget",
                "{0} already holds its own RemotePairing record on the phone, "
                "and it was left untouched — it is just as good as the one "
                "from here. Reopen the app to pair.").format(
                    result.get("app", "GoldenNugget Mobile")))
        elif result.get("sent"):
            self._report(QCoreApplication.translate(
                "Nugget",
                "Pairing file delivered to {0} {1}. Reopen the app to pair.").format(
                    result.get("app", "GoldenNugget Mobile"),
                    result.get("version", "")).strip())
        else:
            # App missing — offer to save the record for a manual import. The
            # bytes are already in hand, so no device round-trip is needed.
            path, _ = QFileDialog.getSaveFileName(
                self,
                QCoreApplication.translate(
                    "Nugget", "GoldenNugget Mobile is not installed — save the pairing file?"),
                os.path.join(os.path.expanduser("~"), f"{self._udid()}.mobiledevicepairing"),
                "Pairing file (*.mobiledevicepairing)")
            if path and result.get("xml"):
                # The bytes are already in hand; writing them needs no thread.
                target = Path(path)
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(result["xml"])
                self._report(QCoreApplication.translate(
                    "Nugget", "Pairing file saved to:\n{0}").format(str(target)))
            else:
                self._report(QCoreApplication.translate(
                    "Nugget", "Pairing file not sent — the app is not installed."))

    def _on_thread_failed(self, error: str):
        self._report(QCoreApplication.translate("Nugget", "Failed: {0}").format(error))

    # --- lifecycle ---

    def _palette_from(self, c):
        return {
            "bg": c.bg_primary,
            "card": c.bg_secondary,
            "chip": c.bg_tertiary,
            "text": c.text_primary,
            "muted": c.text_secondary,
            "border": c.border,
            "accent": c.accent,
            "track": c.bg_tertiary,
            "surfaceHover": c.bg_tertiary,
            "error": c.error if hasattr(c, "error") else "#c62828",
            "onAccent": "#ffffff",
            "badge": "#c62828",
        }

    def _apply_theme_context(self, ctx, c):
        ctx.setContextProperty("themeBgPrimary", c.bg_primary)
        ctx.setContextProperty("themeBgSecondary", c.bg_secondary)
        ctx.setContextProperty("themeBgElevated", c.bg_elevated)
        ctx.setContextProperty("themeBgTertiary", c.bg_tertiary)
        ctx.setContextProperty("themeTextPrimary", c.text_primary)
        ctx.setContextProperty("themeTextSecondary", c.text_secondary)
        ctx.setContextProperty("themeAccent", c.accent)
        ctx.setContextProperty("themeBorder", c.border)
        ctx.setContextProperty("themePalette", self._palette_from(c))

    def _retheme(self):
        c = ColorThemeManager.instance().colors
        ctx = self._quick.rootContext()
        self._apply_theme_context(ctx, c)
        from PySide6.QtGui import QColor
        self._quick.setClearColor(QColor(c.bg_elevated))

    def _fit_window(self, resize: bool = False):
        """Size the window to the layout, never below it.

        The buttons are the dialog's whole point, and a window narrower or
        shorter than the layout needs is exactly what flattens them. The
        layout's preferred size becomes the window minimum, so the dialog can
        be enlarged (a long status message) but never squashed; ``resize``
        also snaps it to that size, which is what opening it does.
        """
        layout = self.layout()
        if layout is None:
            return
        layout.activate()
        natural = layout.sizeHint()
        self.setMinimumSize(natural)
        if resize:
            self.resize(natural)
        elif self.width() < natural.width() or self.height() < natural.height():
            self.resize(max(self.width(), natural.width()),
                        max(self.height(), natural.height()))


# Backwards-compatible alias for callers that still expect a dialog.
MobileHelperDialog = IOSMobileHelperPage
