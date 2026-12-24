"""Ordered GUI bootstrap steps; backend preloading never constructs Qt widgets."""
from dataclasses import dataclass


@dataclass
class BackendPreload:
    done: object
    errors: list

    def wait(self):
        self.done.wait()
        if self.errors:
            raise self.errors[0]


def preload_backend():
    # Preload the device-manager module (pymobiledevice3 and its service deps
    # are the single most expensive import in the app) on a worker thread so it
    # races with the GUI setup below instead of blocking startup. If it is still
    # running or failed, the main-thread import later behaves exactly as it did
    # before — waiting on the module lock or re-raising the error on the main
    # thread. Qt objects are only ever created on the main thread.
    import threading
    _dm_preload_error: list = []
    _dm_preload_done = threading.Event()

    def _preload_device_manager():
        try:
            # Import ONLY the pure-Python pymobiledevice3 backend here. A Qt
            # import on a non-main thread would leak QThreadStorage entries
            # that Qt complains about at exit, so nothing here may pull in
            # widgets — ``src.devicemanagement`` is Qt-free by rule, and the
            # pmd3 services (the
            # single most expensive part) are already in sys.modules.
            import os
            import sys
            _sid_python = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "simpleidevice", "python"))
            if _sid_python not in sys.path:
                sys.path.insert(0, _sid_python)
            import simpleidevice.exceptions
            import simpleidevice.service_connection
            from simpleidevice import ca, usbmux
            from simpleidevice.lockdown import create_using_usbmux
            from simpleidevice.services.diagnostics import DiagnosticsService
            from simpleidevice.services.installation_proxy import (
                InstallationProxyService,
            )
            from simpleidevice.services.mobile_config import MobileConfigService
            from simpleidevice.services.mobilebackup2 import Mobilebackup2Service
        except BaseException as e:  # surfaced on the main thread below
            _dm_preload_error.append(e)
        finally:
            _dm_preload_done.set()

    threading.Thread(target=_preload_device_manager, name="device-manager-preload", daemon=True).start()

    return BackendPreload(_dm_preload_done, _dm_preload_error)


def configure_appearance(app):
    # Register the compiled Qt resource bundle before anything draws an icon.
    from src.qt.resources import ensure_resources
    ensure_resources()

    # Fusion style is required for a custom QPalette to take effect on all
    # platforms (native styles ignore palette tweaks).  The palette is now
    # managed by ColorThemeManager so it can switch between dark/light.
    app.setStyle("Fusion")

    # QML customizes background/contentItem on its controls throughout
    # src/gui/qml. Native Qt Quick Controls styles (Windows, macOS) refuse
    # those customizations and emit a warning per control per instantiate,
    # flooding the session log and stderr. Basic is the style intended for
    # customized controls, and pinning it on every platform also keeps the
    # QML rendering identical across macOS, Windows and Linux. Must be set
    # before any QML engine instantiates a control.
    from PySide6.QtQuickControls2 import QQuickStyle
    QQuickStyle.setStyle("Basic")

    from src.gui.theme import ColorThemeManager
    _color_theme = ColorThemeManager.instance()
    # Pins the colour scheme too, so the OS light/dark setting never leaks in.
    _color_theme.apply_to_app(app)

    # No bundled font: use the platform default UI font.
    print("[init] Font: platform default", flush=True)

    print(f"[init] Qt style: {app.style().objectName()}")



def restore_selected_preset(settings, logger):
    # Restore the preset that was loaded right before the app restarted (pages
    # read the tweak state only once on startup, so the preset must be applied
    # before the window is created). The marker is cleared once applied.
    last_loaded_preset = settings.value("last_loaded_preset", "", type=str)
    if last_loaded_preset:
        try:
            from src.controllers.preset_manager import PresetManager
            if PresetManager().load_preset(last_loaded_preset):
                logger.info("Restored preset: %s", last_loaded_preset)
        except Exception as e:
            logger.error("Failed to restore preset '%s': %s", last_loaded_preset, e)
        finally:
            settings.setValue("last_loaded_preset", "")
            settings.sync()
