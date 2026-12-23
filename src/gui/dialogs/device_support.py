"""Explain the selected device's support using the same local rules as the UI."""


from PySide6.QtCore import (
    Property,
    QT_TRANSLATE_NOOP,
    QCoreApplication,
    QObject,
    Signal,
    Slot,
)

from src.controllers.hotload import HotLoad
from src.devicemanagement.device_capabilities import device_os_text
from src.devicemanagement.passcode_support import current_passcode_theme_reason
from src.gui.ios.compat import compatibility_reasons
from src.gui.qml_support import QmlWindow
from src.gui.theme.theme_manager import connect_visible_theme
from src.tweaks.registry import SPECS
from src.tweaks.tweak_names import TweakID


def support_report(manager):
    tr = lambda text: device_os_text(QCoreApplication.translate("Nugget", text), model)
    version = manager.get_current_device_version() or ""
    model = manager.get_current_device_model() or ""
    safety = HotLoad(manager.pref_manager.settings)
    context = dict(device_version=version, device_model=model)
    hidden = safety.hidden_tweak_names(**context)
    hidden_reasons = safety.hidden_feature_reasons(**context)
    supported = manager.get_current_device_is_supported_by_fork()
    lines = [tr("Device: {0} · iOS {1}").format(model, version)]
    if not supported:
        lines.append(tr("Applying tweaks requires iOS 26.2 or newer."))
    else:
        lines.append(tr("This iOS version is supported by GoldenNugget."))
    lines.append(tr("Availability below follows the app's compatibility rules; it is not a test of effects on the device."))
    available, unavailable, blocked = [], [], []
    groups = {"available": [], "unavailable": [], "blocked": []}
    kill = safety.kill_rule(**context)
    for spec in SPECS:
        if spec.disabled:
            continue
        title = tr(spec.title)
        label = f"{tr(spec.section.value)} — {title}"
        reasons = compatibility_reasons(spec.id, version, model)
        rule = safety.rule_for(spec.id, **context)
        if kill:
            reason = kill.get('reason') or tr('Application blocked by safety rules')
            blocked.append(f"{label}: {reason}")
            groups["blocked"].append((tr(spec.section.value), title, reason))
        elif spec.id.name in hidden:
            reason = hidden_reasons.get(safety.feature_for(spec.id))
            reason = reason or tr('Section hidden by safety rules')
            blocked.append(f"{label}: {reason}")
            groups["blocked"].append((tr(spec.section.value), title, reason))
        elif rule:
            reason = rule.get('reason') or tr('Blocked by safety rules')
            blocked.append(f"{label}: {reason}")
            groups["blocked"].append((tr(spec.section.value), title, reason))
        elif not supported:
            reason = tr('Requires iOS 26.2 or newer')
            unavailable.append(f"{label}: {reason}")
            groups["unavailable"].append((tr(spec.section.value), title, reason))
        elif reasons:
            reason = '; '.join(reasons)
            unavailable.append(f"{label}: {reason}")
            groups["unavailable"].append((tr(spec.section.value), title, reason))
        else:
            available.append(label)
            groups["available"].append((tr(spec.section.value), title, ""))
    for title, entries in ((tr("Blocked by safety rules"), blocked),
                           (tr("Unavailable for this device"), unavailable)):
        lines.extend(["", f"{title} ({len(entries)})", *entries])
    hidden_features = sorted(safety.hidden_features(**context))
    if hidden_features:
        lines.extend(["", tr("Hidden feature pages"), *hidden_features])
    lines.extend(["", tr("Other feature pages")])
    pages = []
    for title, tid in (("PosterBoard", TweakID.PosterBoard),
                       ("Templates", TweakID.Templates),
                       ("Daemons", TweakID.Daemons),
                       ("Status Bar", TweakID.StatusBar),
                       ("Icon Themes", TweakID.IconThemes),
                       ("Passcode Theme", None)):
        rule = kill or (safety.rule_for(tid, **context) if tid is not None else None)
        feature = safety.feature_for(tid)
        if feature in hidden_reasons:
            state = hidden_reasons[feature] or tr("Section hidden by safety rules")
        elif rule:
            state = rule.get("reason") or tr("Blocked by safety rules")
        elif not supported:
            state = tr("Requires iOS 26.2 or newer")
        elif title == "Passcode Theme":
            state = current_passcode_theme_reason(manager) or tr(
                "No additional restrictions listed; setup requirements are shown on the page")
        else:
            state = tr("No additional restrictions listed; setup requirements are shown on the page")
        lines.append(f"{tr(title)}: {state}")
        pages.append((tr(title), state))
    forced = safety.disabled_daemons(**context)
    if forced:
        lines.extend(["", tr("Services forced off by safety rules")])
        lines.extend(f"{name}: {reason or tr('Forced off by safety rules')}"
                     for name, reason in sorted(forced.items()))
    if not safety.is_enabled():
        lines.extend(["", tr("HotLoad safety rules are turned off in Settings.")])
    lines.extend(["", f"{tr('Available registry tweaks')} ({len(available)})", *available])
    return dict(lines=lines, groups=groups, supported=supported,
                model=model, version=version, hidden=hidden_features, pages=pages,
                forced=forced, safety_enabled=safety.is_enabled())


def _section_rows(entries, tr, empty_message):
    """Flatten ``(category, name, reason)`` entries into QML row descriptors."""
    rows = []
    grouped = {}
    for category, name, reason in entries:
        grouped.setdefault(category, []).append((name, reason))
    for category, items in grouped.items():
        rows.append({"kind": "category", "text": category})
        for name, reason in items:
            if name:
                rows.append({"kind": "name", "text": name})
            if reason:
                rows.append({"kind": "reason", "text": reason})
    if not entries:
        rows.append({"kind": "empty", "text": empty_message})
    return rows


def _support_view(manager, report, tr):
    """The report rendered as plain data for ``device_support.qml``."""
    name = getattr(manager, "get_current_device_name", lambda: None)() or report["model"]
    build = getattr(manager, "get_current_device_build", lambda: None)()
    supported = report["supported"]
    info = tr("{0} · iOS {1}").format(report["model"], report["version"])
    if build:
        info += tr(" · Build {0}").format(build)
    if supported:
        explanation = tr(
            "Your iOS version is supported. Some tweaks may still depend on your device or iOS version.")
    else:
        explanation = tr(
            "Applying tweaks requires iOS 26.2 or newer. This device cannot apply tweaks with GoldenNugget.")

    counts = [
        {"value": str(len(report["groups"]["available"])), "label": tr("Available")},
        {"value": str(len(report["groups"]["unavailable"])), "label": tr("Unavailable")},
        {"value": str(len(report["groups"]["blocked"])), "label": tr("Safety Restrictions")},
    ]

    sections = []
    for key, title in (("blocked", QT_TRANSLATE_NOOP("Nugget", "Safety Restrictions")),
                       ("unavailable", QT_TRANSLATE_NOOP("Nugget", "Unavailable on This Device")),
                       ("available", QT_TRANSLATE_NOOP("Nugget", "Available Tweaks"))):
        entries = report["groups"][key]
        if key == "available":
            empty = tr("No tweaks are available for this device.")
        else:
            empty = tr("No restrictions in this category.")
        sections.append({
            "title": tr("{0} ({1})").format(tr(title), len(entries)),
            "rows": _section_rows(entries, tr, empty),
        })

    page_rows = []
    for name_, reason in report["pages"]:
        if reason == tr("No additional restrictions listed; setup requirements are shown on the page"):
            reason = tr("No extra restrictions listed. Check this section for setup instructions.")
        page_rows.append({"kind": "category", "text": name_})
        if reason:
            page_rows.append({"kind": "reason", "text": reason})
    if report["hidden"]:
        page_rows.append({"kind": "category", "text": tr("Hidden Sections")})
        for hidden_name in report["hidden"]:
            page_rows.append({"kind": "name", "text": tr(hidden_name)})
    sections.append({"title": tr("Feature Sections"), "rows": page_rows})

    if report["forced"]:
        rows = [{"kind": "category", "text": tr("Automatically disabled services")}]
        for name_, reason in sorted(report["forced"].items()):
            rows.append({"kind": "name", "text": name_})
            rows.append({"kind": "reason",
                         "text": reason or tr("Disabled by safety rules")})
        sections.append({"title": tr("Services Managed by Safety Rules"), "rows": rows})

    warning = ""
    if not report["safety_enabled"]:
        warning = tr("Automatic safety rules are off. You can turn them back on in Settings → Safety.")

    return {
        "deviceName": name,
        "supported": supported,
        "badge": tr("Supported") if supported else tr("Not Supported"),
        "info": info,
        "explanation": explanation,
        "counts": counts,
        "hint": tr(
            "These checks use your device model, iOS version, and the app’s safety rules. "
            "Available does not mean a tweak has been tested on your device."),
        "warning": warning,
        "sections": sections,
    }


class _DeviceSupportController(QObject):
    """QML-facing report data and close action."""

    changed = Signal()

    def __init__(self, dialog: "DeviceSupportDialog", view: dict):
        super().__init__()
        self._dialog = dialog
        self._view = view

    @Property("QVariantMap", notify=changed)
    def view(self):
        return self._view

    @Slot()
    def closeDialog(self) -> None:
        self._dialog.accept()


class DeviceSupportDialog(QmlWindow):
    def __init__(self, manager, parent=None):
        self._model = manager.get_current_device_model()
        report = support_report(manager)
        view = _support_view(manager, report, self._tr)
        self._controller = _DeviceSupportController(self, view)
        super().__init__(
            "device_support.qml",
            {
                "supportController": self._controller,
                "titleText": self._tr("Device Compatibility"),
                "doneText": self._tr("Done"),
            },
            parent=parent,
            title=self._tr("Device Compatibility"),
            size=(700, 660),
            clear_color="bg_primary",
        )
        self.setMinimumWidth(520)
        self.setObjectName("deviceSupport")
        connect_visible_theme(self)

    def _tr(self, text):
        return device_os_text(QCoreApplication.translate("Nugget", text), self._model)

    def _retheme(self):
        self.apply_theme()
