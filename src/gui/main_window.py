# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

# Defer page imports as well as construction. Keep imports visible to
# PyInstaller and type checkers (PEP 810, Python 3.15+).
__lazy_modules__ = (
    "src.gui.dialogs.mobile_helper_dialog",
    "src.gui.ios.apply",
    "src.gui.ios.catalog",
    "src.gui.ios.daemons",
    "src.gui.ios.icon_themes",
    "src.gui.ios.passcode_theme",
    "src.gui.ios.posterboard",
    "src.gui.ios.presets",
    "src.gui.ios.settings",
    "src.gui.ios.statusbar",
    "src.gui.ios.supervision",
    "src.gui.ios.templates",
    "src.gui.ios.tweaks",
)

import logging
import sys
from typing import TYPE_CHECKING

from PySide6 import QtCore, QtWidgets
from PySide6.QtCore import QCoreApplication

try:
    from shiboken6 import isValid as _shiboken_is_valid
except Exception:
    # Non-*/shiboken-less environments (some frozen builds) always report valid.
    _shiboken_is_valid = lambda _obj: True


def _still_running(worker) -> bool:
    """True when ``worker`` is a live QThread still executing.

    These workers all wire ``finished -> deleteLater``, which frees the C++
    object before the window ever drops its stored reference — so a saved
    worker can already be a dead shiboken wrapper. Probing that wrapper
    raises ``RuntimeError`` ("Internal C++ object already deleted"), which
    must never escape from a closeEvent.
    """
    if worker is None:
        return False
    try:
        if not _shiboken_is_valid(worker):
            return False
        return worker.isRunning()
    except RuntimeError:
        return False

from src.controllers.preset_manager import PresetManager
from src.gui.translator import Translator

if TYPE_CHECKING:
    from src.devicemanagement.device_manager import DeviceManager

from src.gui.dialogs.mobile_helper_dialog import IOSMobileHelperPage
from src.gui.ios.apply import IOSApplyPage
from src.gui.ios.catalog import IOSCatalogPage
from src.gui.ios.connect_placeholder import ConnectDevicePlaceholder
from src.gui.ios.daemons import IOSDaemonsPage
from src.gui.ios.home import IOSHomePage
from src.gui.ios.icon_themes import IOSIconThemesPage
from src.gui.ios.passcode_theme import IOSPasscodeThemePage
from src.gui.ios.posterboard import IOSPosterboardPage
from src.gui.ios.presets import IOSPresetsPage
from src.gui.ios.settings import IOSSettingsPage
from src.gui.ios.statusbar import IOSStatusBarPage
from src.gui.ios.supervision import IOSSupervisionPage
from src.gui.ios.templates import IOSTemplatesPage
from src.gui.ios.tweaks import IOSSectionPage, IOSTweaksPage
from src.gui.main_window_mixins import (
    ApplyMixin,
    DeviceBarMixin,
    NavigationMixin,
    SettingsMixin,
)
from src.gui.page_stack import PageStack
from src.gui.qml_support import QmlPage
from src.gui.theme import ColorThemeManager, t
from src.gui.thread_workers.apply_worker import DeviceMonitorThread
from src.tweaks.registry import Section


class _LoadingLabel(QtCore.QObject):
    """The loading text in the shape the old ``QLabel`` exposed."""

    changed = QtCore.Signal()

    def __init__(self, text: str = ""):
        super().__init__()
        self._text = text or ""

    def text(self) -> str:
        return self._text

    def setText(self, text: str) -> None:
        text = text or ""
        if text != self._text:
            self._text = text
            self.changed.emit()


class PageLoadingSlot(QmlPage):
    """Placeholder stack slot of a reserved page: spinner + Loading text.

    While a page is not built yet this is what the user sees on first
    navigation; the real page replaces it in the same slot (MainWindow.
    _finish_page_build) and stays cached there afterwards.

    The view is ``page_loading.qml``; this page keeps the slot's public shape
    (``label``) and replays the intro animation when the slot is first shown.
    """

    SLIDE_PX = 16  # the intro lift, kept for callers of the old widget

    def __init__(self, engine, parent=None):
        self.label = _LoadingLabel(
            QCoreApplication.translate("Nugget", "Loading… Please Wait"))
        super().__init__(engine, "page_loading.qml", parent=parent)
        self._sync_label()
        self.label.changed.connect(self._sync_label)
        ColorThemeManager.instance().theme_changed.connect(self.apply_theme)

    def _sync_label(self) -> None:
        root = self.item
        if root is not None:
            root.setProperty("loadingText", self.label.text())

    def _reduce_motion(self) -> bool:
        app = QtWidgets.QApplication.instance()
        return bool(app.property("liquid_reduce_motion")) if app is not None else False

    def on_shown(self):
        super().on_shown()
        # One event-loop pass so the view has been laid out; the intro then
        # animates from a true position, not (0, 0).
        QtCore.QTimer.singleShot(0, self, self._play_intro)

    def _play_intro(self):
        root = self.item
        if root is None or not root.isVisible():
            return
        root.setProperty("reduceMotion", self._reduce_motion())
        try:
            root.playIntro()
        except RuntimeError:
            return  # the window was torn down while the intro was queued


class MainWindow(QtWidgets.QMainWindow, DeviceBarMixin, SettingsMixin,
                 NavigationMixin, ApplyMixin):
    IOS_CONTENT_MAX_WIDTH = 1200

    def __init__(self, device_manager: "DeviceManager", translator: Translator):
        super(MainWindow, self).__init__()
        # The app-drawn title strip centres the window title, so this is what
        # puts "GoldenNugget" in the middle of it (and names the window for the
        # OS task switcher).
        self.setWindowTitle("GoldenNugget")
        self.device_manager = device_manager
        self.translator = translator
        self.settings = self.translator.settings
        # Window floor: exactly 1000x600 (min == max). Keep that as the
        # minimum, but let the user grow it: at 600px most pages scroll.
        self.setMaximumSize(16777215, 16777215)  # QWIDGETSIZE_MAX
        self.setSizePolicy(QtWidgets.QSizePolicy.Preferred,
                           QtWidgets.QSizePolicy.Preferred)
        self.apply_in_progress = False
        self.refresh_in_progress = False
        self._close_after_operation = False
        self._closing_workers = []
        self._device_change_refresh_pending = False
        self._device_refresh_timer = QtCore.QTimer(self)
        self._device_refresh_timer.setSingleShot(True)
        self._device_refresh_timer.timeout.connect(self._refresh_after_device_event)
        # False until the first device scan resolves; the connect placeholder
        # must not be shown while that scan is still running (the device list
        # is empty then, even with a phone plugged in).
        self.device_scan_completed = False
        # GoldenNugget Mobile one-shot promo: None until the first scan resolves
        # (no pop-up just because the app started with a phone plugged in),
        # then tracks whether a phone was connected after the last scan.
        self._mobile_promo_prev_connected = None
        self._mobile_promo_shown = False
        self._cache_restore_in_progress = False
        self._cache_restore_thread = None

        self.preset_manager = PresetManager()
        self._preset_autosave_pending = False

        self.loadSettings()
        self._load_last_preset()
        self._register_tweak_autosave()

        self.initial_load = True

        # Color theme manager (single dark palette + accent)
        self._color_theme = ColorThemeManager.instance()
        self._color_theme.theme_changed.connect(self._on_color_theme_changed)

        # build the iOS-style pages stack
        # 0 = home, 1 = tweaks, 2 = posterboard, 3 = daemons, 4 = settings,
        # 5 = statusbar, 6 = apply, 7 = springboard, 8 = internal, 9 = liquidglass,
        # 10 = icon themes, 11 = passcode themes, 12 = presets, 13 = community catalog,
        # 14 = tweak templates, 15 = supervision
        self.ios_pages = PageStack(self)
        self.ios_pages.setStyleSheet(t("page_bg"))
        # Apply the window-wide stylesheet while the stack is still empty. Qt
        # re-polishes every descendant on setStyleSheet, so applying it after
        # the 16 pages exist walked the whole tree a second time (~0.5 s).
        # Pages built below inherit it when they are polished.
        self._apply_global_stylesheet()
        # Only the home page is on screen at startup. Building the other
        # fifteen pages costs ~0.5 s together (settings and status bar alone
        # ~0.18 s each) and most sessions never open more than a few of them,
        # so each one reserves its stack slot now and is constructed on first
        # access (``self.ios_settings`` etc. triggers it, see __getattr__).
        # The slots are what keeps the numeric page indices in the title/action
        # tables below stable.
        self._lazy_pages = {}
        self._pending_page_calls = {}
        # First-open builds queued by navigation (see _defer_page_build):
        # between scheduling and the deferred construction the reserved slot
        # keeps its PageLoadingSlot and page_at must not build under it.
        self._pending_page_builds = set()
        self._page_names = {0: "ios_home"}
        self.ios_home = IOSHomePage(self)
        self.ios_pages.addWidget(self.ios_home)
        self._reserve_page("ios_tweaks", lambda: IOSTweaksPage(self))
        self._reserve_page("ios_posterboard", lambda: IOSPosterboardPage(self))
        self._reserve_page("ios_daemons", lambda: IOSDaemonsPage(self))
        self._reserve_page("ios_settings", lambda: IOSSettingsPage(self))
        self._reserve_page("ios_statusbar", lambda: IOSStatusBarPage(self))
        # Apply is a bottom card, not a stack page: keep an inert slot at
        # index 6 so the numeric page indices above it stay stable, and build
        # the card controller on first use (see ensure_apply_page).
        self._page_names[6] = "ios_apply"
        self.ios_pages.reserve_slot()
        self._reserve_page("ios_springboard", lambda: IOSSectionPage(self, Section.SPRINGBOARD))
        self._reserve_page("ios_internal", lambda: IOSSectionPage(self, Section.INTERNAL))
        self._reserve_page("ios_liquidglass", lambda: IOSSectionPage(self, Section.LIQUID_GLASS))
        self._reserve_page("ios_iconthemes", lambda: IOSIconThemesPage(self))
        self._reserve_page("ios_passthemes", lambda: IOSPasscodeThemePage(self))
        self._reserve_page("ios_presets", lambda: IOSPresetsPage(self))
        self._reserve_page("ios_catalog", lambda: IOSCatalogPage(self))
        self._reserve_page("ios_templates", lambda: IOSTemplatesPage(self))
        self._reserve_page("ios_supervision", lambda: IOSSupervisionPage(self))
        self._reserve_page("ios_mobilehelper", lambda: IOSMobileHelperPage(self))

        # Shared reusable header: one instance for every iOS subpage,
        # reconfigured on page change (title / back / right action).
        from src.gui.nav_bar import NavBar

        self.ios_nav = NavBar(self.ios_pages.qml_engine(), "", on_back=self._go_back)
        self.ios_pages.mount_nav(self.ios_nav.item)
        self._set_navigation_labels()
        self.ios_pages.currentChanged.connect(self._update_shared_nav)
        # QStackedWidget starts on index 0 without emitting currentChanged, so
        # the shared header would keep its default visible state on the
        # full-screen home page until the first navigation. Sync it now; going
        # to a page and back later did the same thing and hid the stale header.
        self._update_shared_nav(self.ios_pages.currentIndex())

        ios_root = QtWidgets.QWidget(self)
        # The shared header spans the window's full width, like a title bar:
        # the traffic-light buttons live over the window's left edge and the
        # back capsule hangs directly under them, so the header must reach that
        # edge on every window size (see ``LiquidNavBar``). Only the page
        # *content* lives in the centred column capped at
        # IOS_CONTENT_MAX_WIDTH — on a wide window full-bleed rows put a switch
        # a screen away from its label.
        ios_root_layout = QtWidgets.QVBoxLayout(ios_root)
        ios_root_layout.setContentsMargins(0, 0, 0, 0)
        ios_root_layout.setSpacing(0)
        # The page stack spans the window; page content is centred and capped
        # at IOS_CONTENT_MAX_WIDTH inside page_stack.qml, so the dock and the
        # header are positioned against the window, not a centred column.
        self.ios_pages.set_content_max_width(self.IOS_CONTENT_MAX_WIDTH)
        ios_root_layout.addWidget(self.ios_pages, 1)
        from src.gui.dock import DockController
        self.bottom_navigation = DockController(self)
        self.ios_pages.mount_overlay(self.bottom_navigation.item)

        # One stack holds the iOS shell and the no-device placeholder; the
        # placeholder covers the whole surface until a supported device shows
        # up (or the user chooses to browse without one).
        self.connect_placeholder = ConnectDevicePlaceholder(self)
        self.content_stack = QtWidgets.QStackedWidget(self)
        self.content_stack.addWidget(ios_root)                # 0 = iOS pages
        self.content_stack.addWidget(self.connect_placeholder)  # 1 = no device
        shell = QtWidgets.QWidget(self)
        shell.setProperty("cls", "central")  # picks up the global #1e1e1e background
        self.shell_layout = QtWidgets.QVBoxLayout(shell)
        self.shell_layout.setContentsMargins(0, 0, 0, 0)
        self.shell_layout.setSpacing(0)
        # LiquidExperience sets margins on this layout to reserve room for the
        # floating dock; with the sidebar gone it simply wraps the content.
        self.body_row = QtWidgets.QHBoxLayout()
        self.body_row.setContentsMargins(0, 0, 0, 0)
        self.body_row.setSpacing(0)
        self.body_row.addWidget(self.content_stack, 1)
        self.shell_layout.addLayout(self.body_row)
        self.setCentralWidget(shell)

        # The window's frame is drawn by the app: the OS title bar is gone and
        # the traffic-light buttons, drag surfaces and edges live here.
        from src.gui.window_chrome import install_window_chrome
        self.window_chrome = install_window_chrome(
            self, self.ios_nav, pages=(self.ios_home,))

        # Back navigation: ESC key and mouse back button go to the home page
        QtWidgets.QApplication.instance().installEventFilter(self)

        # Device changes are delivered by the USB monitor and the refresh
        # worker; the old designer picker/refresh buttons are gone.
        self._device_monitor_thread = DeviceMonitorThread(self)
        self._device_monitor_thread.devices_changed.connect(self._on_device_connection_changed)
        self._device_monitor_thread.usb_devices_changed.connect(self._on_usb_devices_changed)
        self._device_monitor_thread.start()
        self.refresh_devices()
        # The refresh above runs on a worker thread, so the device list is still
        # empty here. _update_device_gate() deliberately does NOT show the
        # connect placeholder until that first scan finishes — otherwise the
        # "No device connected" screen stayed up for the whole scan (seconds)
        # even when a supported phone was already plugged in.
        self._update_device_gate()

        # The initial themed global stylesheet is applied earlier (before the
        # pages are built) so the tree is polished once, not twice.
        from src.gui.experience import LiquidExperience
        self.liquid = LiquidExperience(self)

    def retranslate_navigation(self):
        self.bottom_navigation.retranslate()
        if hasattr(self, "connect_placeholder"):
            self.connect_placeholder.retranslate()
        self._set_navigation_labels()
        self._update_shared_nav(self.ios_pages.currentIndex())

    def _set_navigation_labels(self):
        self._ios_page_titles = {
            0: "GoldenNugget",
            1: QtCore.QCoreApplication.translate("Nugget", "Tweaks"),
            2: "PosterBoard",
            3: QtCore.QCoreApplication.translate("Nugget", "Daemons"),
            4: QtCore.QCoreApplication.translate("Nugget", "Settings"),
            5: QCoreApplication.translate("Nugget", "Status Bar"),
            6: QCoreApplication.translate("Nugget", "Apply"),
            7: QtCore.QCoreApplication.translate("Nugget", "SpringBoard"),
            8: QtCore.QCoreApplication.translate("Nugget", "Internal"),
            9: QtCore.QCoreApplication.translate("Nugget", "Liquid Glass"),
            10: QtCore.QCoreApplication.translate("Nugget", "Icon Themes"),
            11: QCoreApplication.translate("Nugget", "Passcode Theme"),
            12: QCoreApplication.translate("Nugget", "Presets"),
            13: QCoreApplication.translate("Nugget", "Community Catalog"),
            14: QCoreApplication.translate("Nugget", "Templates"),
            15: QCoreApplication.translate("Nugget", "Supervision"),
            16: QCoreApplication.translate("Nugget", "Mobile"),
        }
        self._nav_right_actions = {
            # Resolved lazily: the action belongs to a page that may not be
            # built yet (see _reserve_page). The lambda CALLS the page's
            # method — returning the bound method instead invoked nothing and
            # left every header button silently dead. A page may register a
            # single (text, callback) pair or a tuple of them, drawn left to
            # right; a third element, "danger", paints it in the error colour.
            2: (
                (QCoreApplication.translate("Nugget", "Reset PosterBoard"),
                 lambda: self.ios_posterboard._reset_posterboard(), "danger"),
                (QCoreApplication.translate("Nugget", "+ Add Tendies"),
                 lambda: self.ios_posterboard.show_add_tendies_dialog()),
            ),
            14: (QCoreApplication.translate("Nugget", "+ Import Templates"),
                 lambda: self.ios_templates.show_add_templates_dialog()),
            11: (QCoreApplication.translate("Nugget", "+ Theme"),
                 lambda: self.ios_passthemes.choose_theme_dialog()),
            10: (QCoreApplication.translate("Nugget", "Reset Icon Themes"),
                 lambda: self.ios_iconthemes._reset_themes(), "danger"),
        }

    def _reserve_page(self, name: str, factory):
        """Reserve an index. Only direct navigation needs a loading screen."""
        index = self.ios_pages.reserve_slot()
        self._lazy_pages[name] = (index, factory)
        self._page_names[index] = name

    def page_at(self, index: int):
        """Return the page in a stack slot, building it if still reserved.

        Page navigation goes through the index (``set_ios_page``), so the slot
        has to resolve to the real widget before the stack shows it. While a
        first-open build is queued (see ``_defer_page_build``) the loading
        screen stays in the slot instead of building under the spinner.
        """
        name = getattr(self, "_page_names", {}).get(index)
        if name is not None and name in self._lazy_pages:
            if name in self._pending_page_builds:
                return self.ios_pages.widget(index)
            return self._build_lazy_page(name)
        return self.ios_pages.widget(index)

    def _build_lazy_page(self, name: str):
        """Construct a reserved page in place and return it."""
        entry = self._lazy_pages.pop(name)
        try:
            stack = self.ios_pages
            index, factory = entry
            page = factory()
            stack.replace_slot(index, page)
        except BaseException:
            # The placeholder is untouched while the factory runs, so putting
            # the reservation back keeps the page buildable: without this a
            # failed first build removed the name forever and every later
            # access died with a bare AttributeError (catalog.showEvent crash).
            self._lazy_pages[name] = entry
            raise
        setattr(self, name, page)
        for method, args, kwargs in self._pending_page_calls.pop(name, ()):
            try:
                getattr(page, method)(*args, **kwargs)
            except Exception:  # a missing hook must never break navigation
                pass
        return page

    def _defer_page_build(self, index: int, name: str):
        """First navigation to a reserved page: show the loading screen now.

        The stack is switched to the reserved slot immediately (currentChanged
        updates the shared header), so the spinner + "Loading… Please Wait"
        paint while the real page is constructed one timer pass later instead
        of freezing the click handler. Once built the page lives in the slot
        and every later navigation takes the normal cached path.
        """
        stack = self.ios_pages
        if name in self._lazy_pages and name not in self._pending_page_builds:
            if stack.widget(index) is None:
                stack.replace_slot(index, PageLoadingSlot(stack.qml_engine()))
            self._pending_page_builds.add(name)
            logging.getLogger("GoldenNugget.gui").info(
                "Page %s: loading screen shown, build deferred", name)
            QtCore.QTimer.singleShot(
                16, self, lambda: self._finish_page_build(index, name))
        if stack.currentIndex() != index:
            self._stop_page_slide()
            stack.setCurrentIndex(index)
            logging.getLogger("GoldenNugget.gui").info(
                "Page %s: loading screen is now current (index %s)", name, index)

    def _finish_page_build(self, index: int, name: str):
        """Deferred first-open build: construct the page in its reserved slot."""
        self._pending_page_builds.discard(name)
        if name not in self._lazy_pages:
            logging.getLogger("GoldenNugget.gui").info(
                "Page %s: deferred build skipped — built elsewhere already", name)
            return
        try:
            self._build_lazy_page(name)
        except RuntimeError:
            if not _shiboken_is_valid(self):
                return  # window torn down while the build was queued
            logging.getLogger("GoldenNugget.gui").exception(
                "Page %s: deferred build failed", name)
            import traceback

            from src.gui.crash_ui import show_error_dialog
            show_error_dialog(
                f"Failed to load the {index} page ({name})",
                traceback.format_exc())
            return
        except Exception:
            # The build failing must never leave the loading screen in the
            # slot with no visible signal; surface it through the crash
            # machinery (which presents a dialog on the GUI thread) rather
            # than silently parking the user on the spinner.
            logging.getLogger("GoldenNugget.gui").exception(
                "Page %s: deferred build failed", name)
            import traceback

            from src.gui.crash_ui import show_error_dialog
            show_error_dialog(
                f"Failed to load the {index} page ({name})",
                traceback.format_exc())
            return
        logging.getLogger("GoldenNugget.gui").info(
            "Page %s: first-open build finished", name)
        if self.ios_pages.currentIndex() != index:
            return  # navigated elsewhere while loading — keep that page up
        page = self.ios_pages.widget(index)
        if (hasattr(page, "_retheme")
                and getattr(page, "_applied_theme_revision", -1)
                != self._color_theme.revision):
            page._retheme()
            page._applied_theme_revision = self._color_theme.revision
        self._update_shared_nav(index)

    def call_on_page(self, name: str, method: str, *args, **kwargs):
        """Call a page method now if the page exists, else when it is built.

        Startup code configures pages that are no longer constructed up front
        (``LiquidExperience._clean_home`` sets the Apply page's status-only
        mode); the call is replayed on construction instead of forcing it.
        """
        page = self.__dict__.get(name)
        if page is not None:
            return getattr(page, method)(*args, **kwargs)
        self._pending_page_calls.setdefault(name, []).append((method, args, kwargs))
        return None

    def built_page(self, name: str):
        """Return a reserved page only if it was already constructed.

        Use this for probes: plain ``getattr`` on a reserved name builds the
        page, which is the point for navigation but pure cost for a check.
        """
        return self.__dict__.get(name)

    def ensure_apply_page(self):
        """Return the Apply bottom-card controller, building it on first use."""
        page = self.__dict__.get("ios_apply")
        if page is None:
            page = IOSApplyPage(self)
            self.ios_apply = page
        return page

    def __getattr__(self, name: str):
        # QWidget raises AttributeError for unknown attributes; the reserved
        # page names resolve by building the page on first access.
        lazy = self.__dict__.get("_lazy_pages")
        if lazy and name in lazy:
            return self._build_lazy_page(name)
        raise AttributeError(
            f"{type(self).__name__!r} object has no attribute {name!r}")

    def run_first_launch_prompts(self):
        """Present the first-launch dialogs AFTER the window is on screen.

        Running them inside __init__ (before show()) opens them over an
        unmapped parent, which on several platforms renders them transparent
        and stuttering. Called from main_app right after widget.show().
        """
        # The first-launch interface picker is gone; consume the stale marker
        # so an older install is never asked again.
        if not self.settings.value("ui/interface_choice_done", False, type=bool):
            self.settings.setValue("ui/interface_choice_done", True)
            self._sync_settings()

        # Updated since the last run: show the What's New window (once per
        # version; fresh installs start silent).
        from src.gui.dialogs.whats_new import maybe_show_whats_new
        maybe_show_whats_new(self, self.settings)

        # First launch: remind the user to back up the device before tweaking
        # (keeps asking until they confirm a backup was made)
        if not self.settings.value("backup_prompt_done", False, type=bool):
            if self.prompt_first_launch_backup():
                self.settings.setValue("backup_prompt_done", True)
                self._sync_settings()

        # Linux: usbmuxd is required to see an iPhone.
        # Offer to install it (the system asks for the password).
        if "--test-mode" not in sys.argv:
            from src.gui.dialogs.linux_deps_dialog import (
                prompt_and_install,
                should_prompt_on_startup,
            )
            if should_prompt_on_startup(self):
                prompt_and_install(self, from_startup=True)

    # ---- Color theme reactivity ------------------------------------------

    def _apply_global_stylesheet(self):
        """Re-apply the global stylesheet using the current color theme."""
        from src.gui.liquid.overlay import liquid_overlay_css
        # One stylesheet for the whole window: the base template plus the
        # liquid overlay (inputs/scrollbars/sliders). Composing them here keeps
        # the tree polished once — a second setStyleSheet after startup would
        # walk every widget again (~0.3 s).
        self.setStyleSheet(t("global") + liquid_overlay_css())
        # Also update the QPalette so native widgets pick up the colors
        self._color_theme.apply_to_app()
        # Re-style the ios_pages stack. Its sheet only paints the page
        # background, which an accent change never alters, so an unchanged
        # sheet must not be re-set: setStyleSheet re-polishes the largest
        # subtree even when the string is identical.
        page_bg = t("page_bg")
        if self.ios_pages.styleSheet() != page_bg:
            self.ios_pages.setStyleSheet(page_bg)

    def _on_color_theme_changed(self):
        """Called when the color theme (accent) changes."""
        self._apply_global_stylesheet()
        page = self.ios_pages.currentWidget()
        if page is not None and hasattr(page, "_retheme"):
            page._retheme()
            page._applied_theme_revision = self._color_theme.revision

    def closeEvent(self, event):
        """Guard window close so device threads never get destroyed mid-run.

        Destroying a QThread object while its native thread is still running
        is what produces the "QThread: Destroyed while thread '' is still
        running" crash — and for a restore/apply it can cut the device
        operation short right in the middle of a Manifest.db write, leaving
        the backup corrupted (the reported MBErrorDomain/205 fallout).
        """
        terminating = []
        running_workers = []
        pt_worker = getattr(self.built_page("ios_passthemes"), "_worker", None)
        pairing_worker = getattr(
            self.built_page("ios_settings"), "_reset_pairing_thread", None)
        candidates = (
            (QCoreApplication.translate("Nugget", "apply/reset"),
             getattr(self, "apply_in_progress", False),
             getattr(self, "worker_thread", None)),
            (QCoreApplication.translate("Nugget", "data restore"),
             getattr(self, "_cache_restore_in_progress", False),
             getattr(self, "_cache_restore_thread", None)),
            (QCoreApplication.translate("Nugget", "passcode theme write"),
             _still_running(pt_worker), pt_worker),
            (QCoreApplication.translate("Nugget", "pairing reset"),
             _still_running(pairing_worker), pairing_worker),
        )
        for label, active, worker in candidates:
            if active:
                terminating.append(label)
                if _still_running(worker):
                    running_workers.append(worker)
        if terminating:
            if getattr(self, "_close_after_operation", False):
                event.ignore()
                return
            from src.gui.dialogs.confirmation import ask_confirmation
            confirmed = ask_confirmation(
                self,
                QCoreApplication.tr("Background device operation"),
                QCoreApplication.translate(
                    "Nugget",
                    "A device %1 is running. Closing now can interrupt it "
                    "mid-write and leave the protective backup corrupted.\n\n"
                    "Close anyway?").replace(
                        "%1", " and ".join(terminating)),
                QCoreApplication.translate("Nugget", "Close Anyway"),
                destructive=True,
                icon=":/icon/restore-warning.svg",
            )
            if not confirmed:
                event.ignore()
                return
            # User insisted: let the operation wind down on its own so the
            # thread is not destroyed mid-run. Never worker.wait() here: that
            # froze the window for the rest of a long apply, and the worker's
            # password/choice prompts could not be answered from the blocked
            # main thread. Hide the window and close when the work is done.
            try:
                from src.gui.exit_guard import request_exit
                request_exit(quit_now=False)
            except Exception:
                pass
            self._defer_close_until_idle(running_workers)
            event.ignore()
            return
        try:
            from src.gui.exit_guard import request_exit
            request_exit()
        except Exception:
            pass
        self._device_selection_closing = True
        self._posterboard_waiting = {}
        for worker in list(getattr(self, "_posterboard_selection_workers", {}).values()):
            if _still_running(worker) and not worker.wait(2000):
                event.ignore()
                return
        if not self.ios_home.stop_device_info():
            event.ignore()
            return
        if not self.ios_home._device_preview.stop() or not self.ios_home._picker_preview.stop():
            event.ignore()
            return
        scan_worker = getattr(self, "refresh_worker_thread", None)
        if _still_running(scan_worker):
            try:
                scan_worker.wait(8000)
            except RuntimeError:
                pass
        # Cosmetic, but still a QThread: it is parented to the window, so it
        # must not be destroyed while it is counting.
        badge_worker = getattr(self.ios_home, "_catalog_badge_worker", None)
        if _still_running(badge_worker):
            try:
                badge_worker.wait(5000)
            except RuntimeError:
                pass
        monitor_worker = getattr(self, "_device_monitor_thread", None)
        if _still_running(monitor_worker):
            monitor_worker.request_stop()
            try:
                monitor_worker.wait(10000)
            except RuntimeError:
                pass
        try:
            from src.gui.exit_guard import request_exit
            request_exit()
        except Exception:
            pass
        self._flush_autosave()
        super().closeEvent(event)

    def _defer_close_until_idle(self, workers):
        """Hide the window now and finish closing once ``workers`` ended."""
        self._close_after_operation = True
        self._closing_workers = list(workers)
        for worker in self._closing_workers:
            control = getattr(worker, "find_my_wait", None)
            if control is not None:
                try:
                    control.cancel()
                except Exception:
                    pass
        self.hide()
        for worker in self._closing_workers:
            for name in ("finished_with_result", "finished"):
                signal = getattr(worker, name, None)
                if signal is None:
                    continue
                try:
                    signal.connect(self._close_when_workers_done)
                except (RuntimeError, TypeError):
                    pass
        QtCore.QTimer.singleShot(0, self._close_when_workers_done)

    def _close_when_workers_done(self, *_args):
        if not getattr(self, "_close_after_operation", False):
            return
        for worker in getattr(self, "_closing_workers", ()):
            if _still_running(worker):
                return
        if (getattr(self, "apply_in_progress", False)
                or getattr(self, "_cache_restore_in_progress", False)):
            return
        self._close_after_operation = False
        self._closing_workers = []
        self.close()
