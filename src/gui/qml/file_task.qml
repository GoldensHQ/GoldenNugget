// Indeterminate local file task progress dialog.
// Context: taskTitle, themePalette.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 14

        Text {
            Layout.fillWidth: true
            text: taskTitle
            color: themePalette.text
            font.pixelSize: 14
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        Rectangle {
            id: bar
            Layout.fillWidth: true
            Layout.preferredHeight: 8
            radius: 4
            color: themePalette.track
            clip: true

            Rectangle {
                id: indicator
                width: bar.width * 0.34
                height: parent.height
                radius: 4
                color: themePalette.accent

                SequentialAnimation on x {
                    running: true
                    loops: Animation.Infinite
                    NumberAnimation {
                        from: 0
                        to: Math.max(0, bar.width - indicator.width)
                        duration: 1000
                        easing.type: Easing.InOutQuad
                    }
                    NumberAnimation {
                        from: Math.max(0, bar.width - indicator.width)
                        to: 0
                        duration: 1000
                        easing.type: Easing.InOutQuad
                    }
                }
            }
        }
    }
}
