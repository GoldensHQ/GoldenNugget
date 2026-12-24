// iPhone Preview dialog: Lock Screen + Home Screen drawing and legend.
// dialogController / twinScene come from src/gui/dialogs/device_twin.py.

import QtQuick
import QtQuick.Layouts
import GoldenNugget 1.0

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        dialogController.accept()
        event.accepted = true
    }
    Keys.onReturnPressed: (event) => {
        dialogController.accept()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        anchors.topMargin: 20
        anchors.bottomMargin: 20
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: dialogController.heading
            color: themePalette.text
            font.pixelSize: 20
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        Item {
            Layout.fillWidth: true
            Layout.fillHeight: true

            TwinCanvas {
                id: canvas
                objectName: "dialogTwinCanvas"
                anchors.fill: parent
                controller: twinScene
            }
        }

        Text {
            Layout.fillWidth: true
            text: dialogController.legend
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Item { Layout.fillWidth: true }

            ActionSurface {
                Layout.preferredWidth: 120
                Layout.preferredHeight: 44
                originalRadius: 14
                color: closeHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: dialogController.closeText
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: closeHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.accept()
                }
            }
        }
    }

    Component.onCompleted: forceActiveFocus()
}
