// Tendie lock-screen preview chrome (hint + Light/Dark variant + Close)
// drawn around the native PhoneFrame the dialog hosts.
// previewController comes from src/gui/dialogs/tendie_preview_dialog.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    ColumnLayout {
        id: column
        anchors.fill: parent
        spacing: 10

        Text {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: previewController.hintText
            color: themePalette.muted
            font.pixelSize: 13
            font.weight: Font.Medium
            wrapMode: Text.WordWrap
        }

        ActionSurface {
            visible: previewController.variantVisible
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: variantLabel.implicitWidth + 32
            Layout.preferredHeight: 32
            originalRadius: 8
            color: variantArea.containsMouse
                   ? themePalette.surfaceHover : themePalette.card
            border.width: 1
            border.color: themePalette.border

            Text {
                id: variantLabel
                anchors.centerIn: parent
                text: previewController.variantText
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: variantArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: previewController.pressVariant()
            }
        }

        ActionSurface {
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: closeLabel.implicitWidth + 32
            Layout.preferredHeight: 32
            originalRadius: 8
            color: closeArea.containsMouse
                   ? themePalette.surfaceHover : themePalette.card
            border.width: 1
            border.color: themePalette.border

            Text {
                id: closeLabel
                anchors.centerIn: parent
                text: previewController.closeText
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: closeArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: previewController.pressClose()
            }
        }

        Item { Layout.fillHeight: true }
    }
}
