# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

import time
from pathlib import Path

from PySide6.QtCore import QEvent, QObject, QRect, Qt, QTimer
from PySide6.QtWidgets import (
    QAbstractButton,
    QApplication,
    QComboBox,
    QDialog,
    QLineEdit,
    QWidget,
)

from awesomeui.liquid.pulse_overlay import show_pulse_overlay as PulseOverlay
from src.gui.liquid.controls import LiquidDangerButton
from src.gui.liquid.motion import animate
from src.gui.liquid.panels import DeviceDrawer, RestoreDrawer
from src.gui.liquid.reveal import DevicePeek, PageReveal
from src.gui.notifications import notify
from src.gui.qml_support import QmlView
from src.gui.theme import ColorThemeManager

_DEVICE_NAMES: dict | None = None


def _device_display_names() -> dict:
    """``product_type -> display_name`` for every known iPhone/iPad.

    ``LiquidExperience.refresh`` runs on a 500 ms timer and used to import the
    model table and scan it linearly on every tick just to label the device
    button; the table never changes during a session.
    """
    global _DEVICE_NAMES
    if _DEVICE_NAMES is None:
        from simpleidevice.irecv_devices import IRECV_DEVICES
        _DEVICE_NAMES = {item.product_type: item.display_name for item in IRECV_DEVICES}
    return _DEVICE_NAMES


class _TransparentQmlView(QmlView):
    """QML view composited over the window with no background of its own.

    The window chrome uses the same pattern: a ``QQuickWidget`` whose clear
    colour is transparent, so the page underneath stays visible. Non-
    interactive views pass every pointer event through to the widgets below.
    """

    def __init__(self, qml_name: str, properties: dict | None = None,
                 parent=None, *, interactive: bool = False):
        super().__init__(qml_name, properties, parent)
        self.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        self.quick.setClearColor(Qt.GlobalColor.transparent)
        self.quick.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.quick.setAttribute(Qt.WidgetAttribute.WA_NoSystemBackground, True)
        if not interactive:
            self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)
            self.quick.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def apply_theme(self) -> None:
        super().apply_theme()
        # QmlView paints the page background by default; this overlay must not.
        self.quick.setClearColor(Qt.GlobalColor.transparent)


class _QmlButtonAnchor(QWidget):
    """Invisible QWidget mirror of a QML button.

    The drawer and the restore sheet position themselves against a widget
    (width/mapTo/rect), and the QML button is not one. The anchor follows the
    QML item's geometry and forwards the text/enabled calls to it, so those
    panels keep working while the page itself is QML.
    """

    def __init__(self, window, button):
        super().__init__(window)
        self._button = button
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.hide()

    def sync_geometry(self):
        item = getattr(self._button, '_item', None)
        if item is None:
            return
        from PySide6.QtCore import QPointF
        point = item.mapToGlobal(QPointF(0, 0)).toPoint()
        if self.parentWidget() is not None:
            point = self.parentWidget().mapFromGlobal(point)
        self.setGeometry(point.x(), point.y(),
                         max(1, int(item.width())), max(1, int(item.height())))

    def setText(self, text):
        self._button.setText(text)

    def setAccessibleName(self, text):
        self._button.setAccessibleName(text)

    def setToolTip(self, text):
        self._button.setToolTip(text)

    def set_hover_locked(self, locked):
        self._button.set_hover_locked(locked)


class LiquidExperience(QObject):
    def __init__(self,window):
        super().__init__(window)
        self.window=window
        QApplication.instance().setProperty("liquid_card_density",window.settings.value("liquid/card_density","comfortable"))
        # Was set by the removed App Settings drawer; the Settings page owns
        # the switch now, but the property must exist before any animation.
        QApplication.instance().setProperty("liquid_reduce_motion",window.settings.value("liquid/reduce_motion",False,type=bool))
        QApplication.instance().setProperty("liquid_simple_glass", False)
        self.home=window.ios_home
        self.last_device=''
        self.update_shown=False
        self.device=DeviceDrawer(window)
        self.restore=RestoreDrawer(window)
        self.border=_TransparentQmlView("experience_update_border.qml", parent=window)
        self.border.hide()
        border_root=self.border.quick.rootObject()
        if border_root is not None:
            border_root.setProperty(
                "reduceMotion", bool(QApplication.instance().property("liquid_reduce_motion")))
        # The visible device pill moved into the dock (the dock's device
        # entry). This invisible widget only mirrors that entry's rect: the
        # drawer and the hover peek are positioned against a QWidget.
        self.device_button=QWidget(window)
        self.device_button.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.device_button.hide()
        self.peek=DevicePeek(window)
        self.home._device_preview.preview_changed.connect(self.peek.refresh_preview)
        self._clean_home()
        self._style()
        self.reserve_dock_space()
        self.poll=QTimer(self)
        self.poll.setInterval(500)
        self.poll.timeout.connect(self.refresh)
        self.poll.start()
        QApplication.instance().installEventFilter(self)
        window.ios_pages.currentChanged.connect(self.page_transition)
        ColorThemeManager.instance().theme_changed.connect(self._style)
        window.settings.setValue('ui/interface_choice_done',True)
        QTimer.singleShot(0,self.refresh)

    def _clean_home(self):
        home=self.home
        home.configure_experience()
        home.support_panel.title.setText('Developers')
        home.catalog_card.setMinimumHeight(58)
        home.catalog_card.show()
        home.mobile_row.show()
        self._apply_anchor=_QmlButtonAnchor(self.window,home.apply_btn)
        self._restore_anchor=_QmlButtonAnchor(self.window,home.restore_btn)
        home.apply_btn.setText('Apply Changes')
        home.apply_btn.setAccessibleName('Apply Changes')
        home.apply_btn.setToolTip('Apply Changes')
        try:
            home.apply_btn.clicked.disconnect(home.open_apply_classic)
        except (RuntimeError, TypeError):
            pass
        home.apply_btn.clicked.connect(self.restore.activate)
        self.restore_button=home.restore_btn
        from src.gui.liquid.restore_changes_panel import RestoreChangesPanel
        self.restore_changes_panel=RestoreChangesPanel(self.window)
        self.restore_button.clicked.connect(self._open_restore_changes)

    def _style(self):
        nav=getattr(self.window,'ios_nav',None)
        if nav is not None:
            nav._retheme()

    def position_device(self):
        """Mirror the dock's device entry for the drawer and peek anchors."""
        rect=self.window.bottom_navigation.device_rect_in_window()
        if rect.isValid() and not rect.isEmpty() and self.device_button.geometry()!=rect:
            self.device_button.setGeometry(rect)

    def _on_device_hover(self, hovered: bool):
        if hovered:
            if self.last_device and not self.device.isVisible():
                self.peek.peek(hold=True)
        else:
            self.peek.hide_timer.start(500)

    def reserve_dock_space(self):
        dock=self.window.bottom_navigation
        # The dock is a QML overlay of the page stack now: the pages run under
        # it and reserve their own bottom inset, so the shell keeps no margins.
        self.window.body_row.setContentsMargins(0,0,0,0)
        dock.position()
        self._sync_anchors()

    def _open_restore_changes(self):
        self._restore_anchor.sync_geometry()
        self.restore_changes_panel.activate(self._restore_anchor)

    def _sync_anchors(self):
        for anchor in (getattr(self,'_apply_anchor',None),
                       getattr(self,'_restore_anchor',None)):
            if anchor is not None:
                anchor.sync_geometry()

    def _sync_home_action_hover(self):
        """Keep the Apply/Restore pills out of the dock popup.

        ``LiquidActionButton`` paints its hover bulge through a window-level
        copy (``ActionStretchSurface``) that it raises above every sibling, so
        a hovered Apply/Restore pill drew over the open dock popup. Locking the
        hover hides that copy; the drawer and sheet locks stay in force while
        they are open.
        """
        popup=getattr(self.window.bottom_navigation,'popup',None)
        open_=popup is not None and popup.isVisible()
        self.home.apply_btn.set_hover_locked(open_ or self.restore.isVisible())
        self.restore_button.set_hover_locked(open_ or self.restore_changes_panel.isVisible())

    def eventFilter(self,target,event):
        kind=event.type()
        panel=getattr(self,'restore_changes_panel',None)
        if kind in (QEvent.Show,QEvent.Hide):
            popup=getattr(self.window.bottom_navigation,'popup',None)
            if target is popup:
                self._sync_home_action_hover()
            elif target is self.restore or (panel is not None and target is panel):
                # Deferred: the drawer/sheet sets its own lock in its show/hide
                # handler, which runs after the filter, and the last word must
                # be ours.
                QTimer.singleShot(0,self._sync_home_action_hover)
        if panel is not None and panel.isVisible():
            if kind==QEvent.MouseButtonPress and isinstance(target,QWidget):
                point=event.globalPosition().toPoint()
                inside=panel.rect().contains(panel.mapFromGlobal(point))
                self._restore_anchor.sync_geometry()
                opener=self._restore_anchor.rect().contains(self._restore_anchor.mapFromGlobal(point))
                if not inside and not opener:
                    panel.hide()
            elif target is self.window and kind==QEvent.Resize:
                panel.reposition()
        if kind==QEvent.MouseButtonPress and self.device.isVisible() and isinstance(target,QWidget):
            point=event.globalPosition().toPoint()
            inside=self.device.rect().contains(self.device.mapFromGlobal(point))
            opener=self.device_button.rect().contains(self.device_button.mapFromGlobal(point))
            if not inside and not opener:
                self.device.hide()
        if kind==QEvent.MouseButtonPress and self.restore.isVisible() and isinstance(target,QWidget):
            point=event.globalPosition().toPoint()
            inside=self.restore.rect().contains(self.restore.mapFromGlobal(point))
            self._apply_anchor.sync_geometry()
            anchor=self._apply_anchor
            opener=anchor.rect().contains(anchor.mapFromGlobal(point))
            if not inside and not opener:
                self.restore.hide()
        if kind==QEvent.KeyPress and event.key()==Qt.Key_Escape:
            panels=[self.window.bottom_navigation.popup,self.device,self.restore,self.restore_changes_panel]
            if any(panel.isVisible() for panel in panels):
                for panel in panels:
                    panel.hide()
                return True
        if target is self.window and kind in (QEvent.Resize,QEvent.Show):
            self.position_device()
            self.device_button.raise_()
            self.border.setGeometry(self.window.rect())
            if self.restore.isVisible():
                self.restore.reposition()
            if self.device.isVisible():
                self.device.reposition()
        if kind==QEvent.MouseButtonPress and isinstance(target,QAbstractButton):
            text=(target.accessibleName()+' '+target.toolTip()).lower()
            star='favorite'in text
            if not star:
                PulseOverlay(target,event.position())
        if kind==QEvent.Show and isinstance(target,QDialog) and target.__class__.__name__ in ('TextInputDialog','NumberInputDialog'):
            if not self.window.settings.value('liquid/reduce_motion',False,type=bool):
                end=target.geometry()
                start=QRect(end.center().x()-80,end.center().y()-35,160,70)
                animate(target,start,end,target.setGeometry,duration=340)
        if kind==QEvent.FocusIn and isinstance(target,(QLineEdit,QComboBox)):
            PulseOverlay(target)
        if kind==QEvent.MouseButtonPress and target is self.window:
            self.window.bottom_navigation.popup.hide()
        return False

    def page_transition(self,*args):
        self.window._stop_page_slide()
        if self.window.ios_pages.currentIndex()!=0 and self.restore.isVisible() and not self.restore._progress_mode:
            self.restore.hide()
        if not hasattr(self,'_page_reveal'):
            self._page_reveal=PageReveal(self.window.ios_pages)
        if self.window.ios_pages.currentIndex()==0:
            self._page_reveal.cancel()
            return
        self._page_reveal.start()

    def clear_passed_category(self):
        nav=self.window.ios_nav
        if time.monotonic()-nav.selection_started<.5:
            return
        page=self.window.ios_pages.currentWidget()
        if page is None or nav.selected_index()<0:
            return
        if not list(self.window._page_section_targets(page)):
            return
        # QML pages keep their own category highlight; nothing to clear here.

    def refresh(self):
        if not self.window.isVisible() or self.window.isMinimized():
            return
        self.clear_passed_category()
        dm=self.window.device_manager
        uid=dm.get_current_device_udid() or ''
        model=dm.get_current_device_model() if uid else ''
        # Cached table: this used to import the model list and scan it on every
        # 500 ms tick.
        name=_device_display_names().get(model,model)
        label=name or ('Device' if uid else 'Connect device')
        dock=getattr(self.window,'bottom_navigation',None)
        if dock is not None:
            dock.set_device_state(label,bool(uid))
        self.position_device()
        self.device.refresh()
        self.restore.refresh()
        if uid and uid!=self.last_device:
            self.arrival()
        if self.last_device and not uid and not self.window.bottom_navigation.operation_active():
            notify('Device disconnected','Reconnect your device to apply changes.')
        self.last_device=uid
        self.home.status_lbl.hide()
        self.home.device_connection.hide()
        if self.home._update_available is True and not self.update_shown:
            self.update_shown=True
            self.show_update()

    def arrival(self):
        if not self.device.isVisible():
            self.peek.peek()

    def show_update(self):
        dock=getattr(self.window,'bottom_navigation',None)
        card=getattr(dock,'bottom_card',None)
        if card is None:
            notify('Update available','A new GoldenNugget version is available.',
                   self.home._show_update_info)
            return

        def _choice(index):
            if index == 0:
                self.home._show_update_info()

        card.show_card(
            title='Update available',
            placeholder='A new GoldenNugget version is available.',
            buttons=[{'label': 'Update'}, {'label': 'Later'}],
            on_choice=_choice,
        )

    def load_preset(self, name):
        import json
        from pathlib import Path

        from src.gui.dialogs.confirmation import ask_confirmation
        from src.gui.ios.compat import compatibility_reasons
        from src.gui.ios.preset_menu import load_preset_flow
        from src.tweaks.registry import SPECS
        from src.tweaks.tweaks import tweaks
        pm=self.window.preset_manager
        try:
            data=json.loads(Path(pm.get_preset_path(name)).read_text()).get('tweaks',{})
        except (OSError,ValueError,AttributeError):
            return
        self.clear_passed_category()
        dm=self.window.device_manager
        version=dm.get_current_device_version() or ''
        model=dm.get_current_device_model() or ''
        unsupported=[spec.id for spec in SPECS
                     if isinstance(data.get(spec.id.name),dict)
                     and data[spec.id.name].get('enabled')
                     and compatibility_reasons(spec.id,version,model)]
        if unsupported:
            device=dm.get_current_device_name() or model or 'this device'
            if not ask_confirmation(self.window,'Preset compatibility',
                    f'This preset contains controls unsupported on {device}. '
                    'Load it with those controls turned off?',confirm_text='Skip unsupported controls'):
                return
        if not load_preset_flow(self.window,self.window,pm,name,restart=False):
            return
        for key in unsupported:
            if key in tweaks:
                tweaks[key].set_enabled(False)
        self.window._save_autosave_preset()
        for page in [self.window.ios_tweaks,self.window.ios_springboard,
                     self.window.ios_internal,self.window.ios_liquidglass]:
            page.rebuild()
        self.window.ios_daemons.refresh_from_tweaks()
        self.window.ios_home.refresh_preset_widget()
        self.window.bottom_navigation.popup.hide()
