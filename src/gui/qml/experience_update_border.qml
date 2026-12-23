// Pulsing golden border shown around the window while an update runs.
// Hosted by src/gui/experience.py; it never takes input.

import QtQuick

Item {
    id: root

    property bool reduceMotion: false
    property real phase: 0

    NumberAnimation on phase {
        from: 0
        to: Math.PI * 2
        duration: 2400
        loops: Animation.Infinite
        running: !root.reduceMotion
    }

    component Glow: Rectangle {
        property int strokeWidth: 2
        property int baseAlpha: 110

        anchors.fill: parent
        anchors.margins: 7
        radius: 20
        color: "transparent"
        border.width: strokeWidth
        border.color: Qt.rgba(233 / 255, 189 / 255, 105 / 255,
                              (baseAlpha / 255) * (0.75 + 0.25 * Math.sin(root.phase)))
    }

    Glow { strokeWidth: 12; baseAlpha: 8 }
    Glow { strokeWidth: 6; baseAlpha: 20 }
    Glow { strokeWidth: 2; baseAlpha: 110 }
}
