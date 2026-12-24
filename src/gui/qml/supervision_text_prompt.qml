// Single-line text prompt.
// Context: dialogController (text), headingText, labelText, cancelText,
// confirmText, themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        dialogController.cancel()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        Text {
            Layout.fillWidth: true
            text: headingText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            text: labelText
            color: themePalette.muted
            font.pixelSize: 13
        }

        TextField {
            id: field
            objectName: "promptField"
            Layout.fillWidth: true
            Layout.preferredHeight: 40
            text: dialogController.text
            color: themePalette.text
            font.pixelSize: 14
            selectByMouse: true
            onTextEdited: dialogController.setText(text)
            onAccepted: dialogController.accept()
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: themePalette.border
            }
            Component.onCompleted: {
                forceActiveFocus()
                selectAll()
            }
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                color: cancelHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: cancelText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.cancel()
                }
            }

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                color: confirmHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    anchors.centerIn: parent
                    text: confirmText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: confirmHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.accept()
                }
            }
        }
    }
}
