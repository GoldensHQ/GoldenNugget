// A button background with a stable outer size and profile-specific relief.
// The caller owns text, hit testing, roles and command dispatch.
import QtQuick

Rectangle {
    id: face
    property int originalRadius: 14
    readonly property var metrics: themePalette.metrics
    radius: themePalette.original ? originalRadius : metrics.button
    border.width: themePalette.original ? 0 : metrics.outline
    border.color: themePalette.border

    Rectangle {
        visible: face.metrics.surface === "raised" || face.metrics.surface === "soft"
        anchors.fill: parent
        radius: parent.radius
        color: "transparent"
        border.width: 1
        border.color: themePalette.dark ? "#1affffff" : "#18000000"
    }
    Behavior on color {
        enabled: !themePalette.original
        ColorAnimation { duration: face.metrics.duration }
    }
}
