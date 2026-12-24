// Risk verdict card driven by riskController (level/color/factors).
// themePalette is set by src/gui/qml_support.py.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.card
    radius: themePalette.original ? 10 : themePalette.metrics.small
    border.width: 1
    border.color: themePalette.border

    Rectangle {
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        width: 4
        radius: 2
        color: riskController.color
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 14
        anchors.topMargin: 10
        anchors.bottomMargin: 10
        spacing: 4

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: "●"
                color: riskController.color
                font.pixelSize: 15
            }
            Text {
                Layout.fillWidth: true
                text: riskController.title
                color: themePalette.text
                font.pixelSize: 15
                font.weight: Font.Bold
                wrapMode: Text.WordWrap
            }
        }

        Repeater {
            model: riskController.factors
            delegate: Text {
                Layout.fillWidth: true
                required property string modelData
                text: modelData
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
                textFormat: Text.PlainText
            }
        }
    }
}
