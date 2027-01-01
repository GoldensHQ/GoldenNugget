// Share a preset as a text code.
// Context properties set by src/gui/dialogs/share_preset.py:
//   themePalette, shareController (codeText/copyText), headingText,
//   hintText, codeAccessible, doneText.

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
                radius: 10
                border.width: 1
                border.color: themePalette.border
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                radius: 12
                color: copyHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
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

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                radius: 12
                color: doneHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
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
