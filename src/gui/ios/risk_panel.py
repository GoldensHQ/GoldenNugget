"""Card that shows a RiskReport: the verdict and its most serious reasons."""

# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

from PySide6.QtCore import Property, QCoreApplication, QObject, Signal, Slot
from PySide6.QtWidgets import QSizePolicy

from src.controllers.risk_assessment import RiskLevel
from src.gui.qml_support import QmlView
from src.gui.theme import ColorThemeManager
from src.gui.theme.theme_manager import connect_visible_theme

_SLOTS = {RiskLevel.LOW: "success", RiskLevel.MEDIUM: "warning", RiskLevel.HIGH: "error"}


class _RiskController(QObject):
    changed = Signal()

    def __init__(self, report, parent=None):
        super().__init__(parent)
        self._report = report
        factors = report.sorted_factors()
        if not factors:
            self._factors = [QCoreApplication.translate(
                "RiskAssessment", "Nothing in this selection is known to cause problems.")]
        else:
            self._factors = ["• " + factor.text for factor in factors[:RiskPanel.MAX_ROWS]]
            if len(factors) > RiskPanel.MAX_ROWS:
                self._factors.append(QCoreApplication.translate(
                    "RiskAssessment", "…and {0} more").format(
                        len(factors) - RiskPanel.MAX_ROWS))
        self._title = report.level.label()

    @Property(str, notify=changed)
    def title(self) -> str:
        return self._title

    @Property(str, notify=changed)
    def color(self) -> str:
        c = ColorThemeManager.instance().colors
        return getattr(c, _SLOTS[self._report.level])

    @Property("QVariantList", notify=changed)
    def factors(self) -> list[str]:
        return self._factors

    @Slot()
    def refresh(self) -> None:
        self.changed.emit()


class RiskPanel(QmlView):
    MAX_ROWS = 4

    def __init__(self, report, parent=None):
        self.report = report
        self._controller = _RiskController(report)
        super().__init__("risk_panel.qml",
                         {"riskController": self._controller},
                         parent=parent,
                         clear_color="bg_secondary")
        self.setObjectName("riskPanel")
        factors = report.sorted_factors()
        self.setToolTip("\n".join("• " + factor.text for factor in factors))
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
        self._retheme()
        connect_visible_theme(self)

    def _retheme(self):
        self.apply_theme()
        self._controller.refresh()
