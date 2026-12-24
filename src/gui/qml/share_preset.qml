// Share a preset as a QR code and a text code.
// Context properties set by src/gui/dialogs/share_preset.py:
//   themePalette, shareController (qrSource/codeText/copyText), headingText,
//   hintText, qrAccessible, codeAccessible, saveText, doneText.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 12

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
            text: hintText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        Item {
            Layout.fillWidth: true
            Layout.preferredHeight: 316

            Rectangle {
                anchors.centerIn: parent
                width: 316
                height: 316
                radius: 12
                color: "#FFFFFF"

                Image {
                    anchors.centerIn: parent
                    width: 300
                    height: 300
                    source: shareController.qrSource
                    fillMode: Image.PreserveAspectFit
                    cache: false
                    sourceSize.width: 300
                    sourceSize.height: 300
                    Accessible.name: qrAccessible
                }
            }
        }

        TextField {
            id: codeField
            Layout.fillWidth: true
            readOnly: true
            selectByMouse: true
            text: shareController.codeText
            color: themePalette.text
            font.pixelSize: 13
            Accessible.name: codeAccessible
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: themePalette.border
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                color: copyHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: shareController.copyText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: copyHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: shareController.copyCode()
                }
            }

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                color: saveHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: saveText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: saveHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: shareController.saveQr()
                }
            }

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                color: doneHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    anchors.centerIn: parent
                    text: doneText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: doneHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: shareController.closeDialog()
                }
            }
        }

        Item { Layout.fillHeight: true }
    }
}
