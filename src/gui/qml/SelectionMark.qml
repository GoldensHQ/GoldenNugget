// Draw over the host's normal selected background, below its content.
import QtQuick

Rectangle {
    id: mark
    required property bool selected
    readonly property string indicator: themePalette.metrics.indicator
    readonly property color ink: themePalette.accent
    anchors.fill: parent
    radius: parent.radius
    visible: !themePalette.original && selected
    color: indicator === "bar" ? "transparent"
           : Qt.rgba(ink.r, ink.g, ink.b, indicator === "tint" ? 0.21 : 0.12)
    border.width: indicator === "frame" ? 1 : 0
    border.color: ink
    Rectangle {
        visible: mark.indicator === "bar"
        width: Math.min(24, parent.width / 2)
        height: 3
        radius: 1.5
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        color: mark.ink
    }
}
