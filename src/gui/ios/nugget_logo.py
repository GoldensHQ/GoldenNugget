"""Animated GoldenNugget mascot."""

from PySide6.QtGui import QPixmap

from src.gui.qml_support import QmlPage


class NuggetLogo(QmlPage):
    def __init__(self, parent=None, *, engine=None):
        super().__init__(engine, "nugget_logo.qml", parent=parent)
        self.setFixedSize(88, 88)
        self.setAccessibleName(self.tr("GoldenNugget"))
        self._pixmap = QPixmap(":/credits/big_nugget.png")

    def pixmap(self):
        """The mascot artwork, for callers that used the old QLabel API."""
        return self._pixmap

    def _retheme(self) -> None:
        self.apply_theme()
