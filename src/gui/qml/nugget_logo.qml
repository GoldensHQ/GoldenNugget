// Animated GoldenNugget mascot (sparkles on hover).

import QtQuick

Item {
    id: root

    property real sparkle: 0

    Image {
        anchors.fill: parent
        source: "qrc:/credits/big_nugget.png"
        fillMode: Image.PreserveAspectFit
        smooth: true
    }

    Timer {
        interval: 40
        repeat: true
        running: hover.containsMouse
        onTriggered: root.sparkle += 0.16
    }

    Repeater {
        model: [{ x: 17, y: 12 }, { x: 70, y: 25 }, { x: 64, y: 5 }]

        delegate: Item {
            id: spark
            required property var modelData
            required property int index
            x: modelData.x
            y: modelData.y
            width: 12
            height: 12

            property real strength: hover.containsMouse
                                    ? Math.max(0, Math.sin(root.sparkle + index * 2))
                                    : 0
            property real radius: 1 + strength * 3

            Rectangle {
                anchors.centerIn: parent
                width: spark.radius * 2
                height: 1.4
                color: "#ffe16f"
                opacity: spark.strength * 0.86
            }
            Rectangle {
                anchors.centerIn: parent
                width: 1.4
                height: spark.radius * 2
                color: "#ffe16f"
                opacity: spark.strength * 0.86
            }
        }
    }

    MouseArea {
        id: hover
        anchors.fill: parent
        hoverEnabled: true
    }
}
