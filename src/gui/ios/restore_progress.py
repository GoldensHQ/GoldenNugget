"""Persistent restore progress driven by device-operation stage notifications."""

import os
import re

from PySide6.QtCore import (
    Property,
    QCoreApplication,
    QObject,
    QTimer,
    Signal,
)

from src.devicemanagement.device_capabilities import device_text
from src.gui.ios.feature_icons import FEATURE_ICONS
from src.gui.qml_support import QmlPage

_STAGES = {
    "prepare": ("Preparing files", ":/icon/gear.svg"),
    "backup": ("Back up", ":/icon/hdd.svg"),
    "tweaks": ("Apply changes", ":/icon/toggles.svg"),
    "restore": ("Restore data", ":/icon/phone-download.svg"),
    "media": ("Restore photos & videos", ":/icon/photo.svg"),
    "setup": ("Set up & restart", ":/icon/phone-restart.svg"),
}
_CATEGORY_ICONS = {
    "backup": ":/icon/hdd.svg", "keychain": ":/icon/lock.svg",
    "authentication": ":/icon/lock.svg", "messages": ":/icon/chat.svg",
    "photos": ":/icon/photo.svg", "account": ":/icon/person.svg",
    "home": ":/icon/house.svg", "shortcuts": ":/icon/play-circle.svg",
    "wallpaper": ":/icon/wallpaper.svg", "settings": ":/icon/gear.svg",
    "restart": ":/icon/arrow-clockwise.svg",
}


def _qml_source(path: str) -> str:
    if not path:
        return ""
    if path.startswith(':/'):
        return 'qrc' + path
    if os.path.isabs(path):
        from PySide6.QtCore import QUrl
        return QUrl.fromLocalFile(path).toString()
    return path


def _tr(text):
    return QCoreApplication.translate("RestoreProgress", text)


class _RestoreController(QObject):
    changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._state = {
            "compact": False,
            "phase": _tr("Preparing files"),
            "status": "",
            "percentText": _tr("Waiting…"),
            "progress": -1,
            "afcProgress": -1,
            "afcVisible": False,
            "afcPercentText": "",
            "afcPulseValue": 0.0,
            "phaseValue": 0.0,
            "eta": "",
            "timeVisible": False,
            "steps": [],
            "statusIconPath": _STAGES["prepare"][1],
            "statusIconColor": "",
            "statusIconArtwork": False,
            "warningTitle": _tr("Do not disconnect your iPhone"),
            "warningDetail": _tr(
                "Keep the USB cable connected until GoldenNugget confirms "
                "the restore is complete."),
        }

    @Property("QVariantMap", notify=changed)
    def state(self):
        return self._state

    def update(self, **fields):
        state = dict(self._state)
        state.update(fields)
        self._state = state
        self.changed.emit()


class _TextProxy:
    def __init__(self, controller, key):
        self._controller = controller
        self._key = key

    def setText(self, text):
        self._controller.update(**{self._key: text or ""})

    def text(self):
        return self._controller.state[self._key]

    def clear(self):
        self.setText("")

    def setToolTip(self, _text):
        pass


class _VisibilityProxy:
    def __init__(self, controller, key):
        self._controller = controller
        self._key = key

    def hide(self):
        self._controller.update(**{self._key: False})

    def show(self):
        self._controller.update(**{self._key: True})

    def setVisible(self, visible):
        self._controller.update(**{self._key: bool(visible)})

    def isVisible(self):
        return bool(self._controller.state[self._key])


class RestoreProgressCard(QmlPage):
    def __init__(self, parent=None, *, compact=False, engine=None):
        self._compact = compact
        self._device_model = ""
        self._stage = "prepare"
        self._category = ""
        self._seen = set()
        self._completed = set()
        self._skipped = set()
        self._steps = {}
        self._step_order = []
        self._pending_status = ""
        self._eta_text = ""
        self._combined_restore = False
        self._controller = _RestoreController()
        super().__init__(
            engine,
            "restore_progress.qml",
            {"restoreController": self._controller},
            parent=parent,
            clear_color="bg_primary",
        )
        self._controller.update(compact=bool(compact))
        self.status_label = _TextProxy(self._controller, "status")
        self.time_row = _VisibilityProxy(self._controller, "timeVisible")
        self.eta = _TextProxy(self._controller, "eta")
        self._phase_value = 0.0
        self._pulse = QTimer(self)
        self._pulse.setInterval(30)
        self._pulse.timeout.connect(self._animate_pulse)
        self._status_timer = QTimer(self)
        self._status_timer.setInterval(400)
        self._status_timer.setSingleShot(True)
        self._status_timer.timeout.connect(self._flush_status)
        self._retheme()
        self.start(False)
        self.hide()

    def _tr(self, text):
        return device_text(_tr(text), self._device_model)

    def _animate_pulse(self):
        self._phase_value = (self._phase_value + 0.025) % 1.0
        self._controller.update(
            phaseValue=self._phase_value,
            afcPulseValue=self._phase_value,
        )

    def _set_progress(self, value, text):
        self._controller.update(progress=int(value), percentText=text)
        self._update_pulse()

    def _update_pulse(self):
        state = self._controller.state
        pulsing = (state["progress"] < 0
                   or (state["afcVisible"] and state["afcProgress"] < 0))
        if pulsing:
            if not self._pulse.isActive():
                self._pulse.start()
        else:
            self._pulse.stop()

    def _set_afc_progress(self, value, text=None):
        if value is None or value < 0:
            percent = -1
            label = text if text is not None else self._tr("Waiting…")
        else:
            percent = max(0, min(100, int(round(value))))
            label = text if text is not None else f"{percent}%"
        self._controller.update(
            afcProgress=percent,
            afcVisible=True,
            afcPercentText=label,
        )
        self._update_pulse()

    def set_afc_progress(self, value):
        return self._set_afc_progress(value)

    def start(self, protective, finalization=True, device_model=""):
        self._device_model = device_model
        self._status_timer.stop()
        self._pending_status = ""
        self._stage, self._category = "prepare", ""
        self._combined_restore = False
        self._seen.clear()
        self._completed.clear()
        self._skipped.clear()
        self._steps.clear()
        self._step_order.clear()
        stages = ["backup", "tweaks", "restore"] if protective else ["tweaks"]
        if protective and finalization:
            stages.append("setup")
        for key in stages:
            self._add_step(key, len(self._step_order))
        self._set_progress(-1, self._tr("Waiting…"))
        self._controller.update(
            status=self._tr("Waiting for the operation to start."),
            eta="",
            timeVisible=False,
            afcProgress=-1,
            afcVisible=False,
            afcPercentText="",
        )
        self._eta_text = ""
        self._retheme()

    def _add_step(self, key, index):
        self._steps[key] = True
        index = max(0, min(index, len(self._step_order)))
        self._step_order.insert(index, key)

    def set_stage(self, stage, category=""):
        if stage not in _STAGES:
            return
        if category == "skipped":
            if stage not in self._steps:
                index = (self._step_order.index("setup")
                         if "setup" in self._steps else len(self._step_order))
                self._add_step(stage, index)
            self._skipped.add(stage)
            self._completed.discard(stage)
            self._refresh_stage()
            return
        self._skipped.discard(stage)
        if stage not in self._steps and stage != "prepare":
            self._add_step(stage, len(self._step_order))
        if stage != self._stage and self._stage in self._seen and self._stage not in self._skipped:
            self._completed.add(self._stage)
        if stage == "restore" and "tweaks" not in self._seen and "tweaks" in self._steps:
            self._combined_restore = True
        if category == "media_pending" and "media" not in self._steps:
            index = (self._step_order.index("setup")
                     if "setup" in self._steps else len(self._step_order))
            self._add_step("media", index)
        changed = stage != self._stage
        if changed:
            self._eta_text = ""
            self._controller.update(eta="", timeVisible=False)
            self._flush_status()
            self._status_timer.stop()
            self._pending_status = ""
            if stage not in {"backup", "media"}:
                self._controller.update(
                    afcProgress=-1,
                    afcVisible=False,
                    afcPercentText="",
                )
            # The media stage is the AFC push: keep the protective bar at its
            # completed value instead of pulsing it as a new active progress.
            if stage != "media":
                self._set_progress(-1, self._tr("Waiting…"))
        self._stage, self._category = stage, category
        self._seen.add(stage)
        if category in {"restart", "waiting", "authentication"}:
            self._eta_text = ""
            self._controller.update(eta="", timeVisible=False)
            self._set_progress(-1, self._tr("Waiting…"))
        if changed or stage != "backup":
            self._refresh_stage()
        self.show()

    def set_status(self, text):
        match = (re.search(r"\((\d+(?:\.\d+)?)\s*%\)", text)
                 or re.search(r"(\d+(?:\.\d+)?)\s*%", text))
        if match:
            if self._category == "authentication":
                self._category = ""
                self._refresh_stage()
            percent = max(0, min(100, round(float(match.group(1)))))
            if (self._stage == "media" or self._category == "afc"
                    or "over AFC" in text):
                self._set_afc_progress(percent)
            else:
                self._set_progress(percent, f"{percent}%")
        lines = text.splitlines()
        eta = next((line for line in lines if "Time Left:" in line), "")
        if eta or match or not self._eta_text:
            self._eta_text = eta or self._tr(
                "Time Left: Finishing this stage…"
                if match and float(match.group(1)) >= 100
                else "Time Left: Calculating…")
        time_visible = (self._stage in {"backup", "restore", "media"}
                        and self._category not in {"restart", "waiting", "authentication"})
        self._controller.update(eta=self._eta_text, timeVisible=time_visible)
        body = [line for line in lines if line != eta and line.strip() != "DO NOT UNPLUG"]
        self._pending_status = re.sub(r"\s*\(\d+(?:\.\d+)?%\)", "", "\n".join(body))
        if self._stage != "backup" or self._category == "authentication" or "Low computer storage:" in text:
            self._status_timer.stop()
            self._flush_status()
        elif not self._status_timer.isActive():
            self._flush_status()
            self._status_timer.start()
        self.show()

    def _flush_status(self):
        if self._pending_status:
            self._controller.update(status=self._pending_status)

    def _retheme(self):
        self.apply_theme()
        self._refresh_stage()

    def _refresh_stage(self):
        title = "Restarting iPhone" if self._category == "restart" else _STAGES[self._stage][0]
        if self._stage == "backup":
            title = "Backing up"
        if (self._combined_restore and self._stage == "restore"
                and self._category not in {"restart", "waiting", "authentication"}):
            title = "Restore data & apply changes"
        if ("media" in self._steps and self._stage in {"restore", "media"}
                and self._category not in {"restart", "waiting", "authentication"}):
            title = self._tr("{0} — stage {1} of 2").format(
                self._tr(title), 1 if self._stage == "restore" else 2)
        if self._category == "authentication":
            title = "Unlock your iPhone"

        icon = (":/icon/lock.svg" if self._category == "authentication"
                else _STAGES["backup"][1] if self._stage == "backup"
                else _CATEGORY_ICONS.get(self._category, _STAGES[self._stage][1]))
        artwork = {"tweaks": "Tweaks", "wallpaper": "PosterBoard", "statusbar": "Status Bar",
                   "daemons": "Daemons", "icons": "Icon Themes"}.get(
            self._category, "Tweaks" if self._stage == "tweaks" else None)
        if artwork and self._category != "authentication":
            icon_path = _qml_source(FEATURE_ICONS[artwork])
            icon_color = ""
            is_artwork = True
        else:
            from src.gui.theme import ColorThemeManager
            icon_path = icon
            icon_color = ColorThemeManager.instance().colors.accent
            is_artwork = False

        from src.gui.theme import ColorThemeManager
        colors = ColorThemeManager.instance().colors
        steps = []
        for key in self._step_order:
            state = ("skipped" if key in self._skipped
                     else "active" if key == self._stage
                     else "complete" if key in self._completed
                     else "pending")
            resource = ":/icon/check-circle.svg" if state == "complete" else _STAGES[key][1]
            color = (colors.accent if state == "active"
                     else colors.success if state == "complete"
                     else colors.text_secondary)
            step_title = (self._tr("Restore data & changes")
                          if key == "restore" and self._combined_restore
                          else self._tr(_STAGES[key][0]))
            if state == "skipped":
                step_title = self._tr("{0} — skipped").format(self._tr(_STAGES[key][0]))
            steps.append({
                "title": step_title,
                "state": state,
                "iconPath": resource,
                "color": color,
            })
        self._controller.update(
            phase=self._tr(title),
            steps=steps,
            statusIconPath=icon_path,
            statusIconColor=icon_color,
            statusIconArtwork=is_artwork,
        )