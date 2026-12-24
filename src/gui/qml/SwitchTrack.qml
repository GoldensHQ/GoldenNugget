// The owning row keeps its input handlers, enabled state and model binding.
import QtQuick

Item {
    id: root
    required property bool checked
    readonly property var metrics: themePalette.metrics
    implicitWidth: Math.max(44, metrics.toggleWidth)
    implicitHeight: 26

    Rectangle {
        id: track
        anchors.centerIn: parent
        width: root.metrics.toggleWidth
        height: root.metrics.toggleHeight
        radius: root.metrics.toggleRadius
        color: root.checked ? themePalette.accent : themePalette.track
        border.width: root.checked ? 0 : root.metrics.outline
        border.color: themePalette.muted
        Behavior on color {
            enabled: !themePalette.original
            ColorAnimation { duration: root.metrics.duration }
        }
        Rectangle {
            width: root.metrics.knob
            height: width
            radius: Math.min(width / 2, track.radius)
            y: (track.height - height) / 2
            x: root.checked ? track.width - width - y : y
            color: themePalette.original ? "#ffffff"
                   : root.checked ? themePalette.onAccent
                   : root.metrics.outline ? themePalette.muted : "#ffffff"
            Behavior on x {
                NumberAnimation { duration: root.metrics.duration; easing.type: Easing.OutCubic }
            }
        }
    }
}
