"""Shared presentation for recently added controls."""

# QML-MIGRATION (host to be rewritten): content is QML; the QtWidgets host/chrome -> QtQuick/QML. See docs/QML_MIGRATION.md.

import re

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QSizePolicy

from src.controllers.feature_news import FeatureNews
from src.gui.qml_support import QmlView


def control_title(title):
    return re.sub(r'\s*\((?:Unverified )?Experiment(?:al)?\)\s*', ' ', title, flags=re.IGNORECASE).strip()


class NewBadge(QmlView):
    """Small QML pill shown on controls added in the last three days."""

    def __init__(self, parent=None):
        super().__init__("new_badge.qml", parent=parent)
        self.setObjectName("newBadge")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.quick.setClearColor(QColor(0, 0, 0, 0))
        self.setFixedSize(46, 22)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAccessibleName(self.tr('Added within the last three days'))


def add_new_badge(layout, key, parent=None, index=None):
    remaining = FeatureNews.instance().remaining(key)
    if not remaining:
        return
    badge = NewBadge(parent)
    if index is None:
        layout.addWidget(badge)
    else:
        layout.insertWidget(index, badge)
    expiry = QTimer(badge)
    expiry.setSingleShot(True)
    expiry.timeout.connect(badge.hide)
    expiry.start(max(1, int(remaining * 1000)))
