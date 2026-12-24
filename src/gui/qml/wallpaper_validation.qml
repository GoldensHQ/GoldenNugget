// Check Wallpaper Package dialog.
// Context: wallpaperValidationController (detailsText/saveEnabled/closeEnabled/
// saveText/closeText), themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    Keys.onEscapePressed: (event) => {
        wallpaperValidationController.close()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: themePalette.input
            radius: themePalette.original ? 10 : themePalette.metrics.small
            border.width: 1
            border.color: themePalette.border
            clip: true

            ScrollView {
                id: scroll
                anchors.fill: parent
                anchors.margins: 12
                clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                TextArea {
                    width: scroll.availableWidth
                    text: wallpaperValidationController.detailsText
                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
                    color: themePalette.text
                    selectionColor: themePalette.accent
                    selectedTextColor: themePalette.onAccent
                    font.pixelSize: 14
                    background: null
                    padding: 0
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                id: saveButton
                width: saveLabel.implicitWidth + 32
                height: 42
                originalRadius: 12
                enabled: wallpaperValidationController.saveEnabled
                opacity: saveButton.enabled ? 1.0 : 0.5
                color: saveHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: saveLabel
                    anchors.centerIn: parent
                    text: wallpaperValidationController.saveText
                    color: saveButton.enabled ? themePalette.text : themePalette.muted
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: saveHover
                    anchors.fill: parent
                    enabled: saveButton.enabled
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: wallpaperValidationController.save()
                }
            }

            Item { Layout.fillWidth: true }

            ActionSurface {
                id: closeButton
                width: closeLabel.implicitWidth + 32
                height: 42
                originalRadius: 12
                enabled: wallpaperValidationController.closeEnabled
                opacity: closeButton.enabled ? 1.0 : 0.5
                color: closeHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: closeLabel
                    anchors.centerIn: parent
                    text: wallpaperValidationController.closeText
                    color: closeButton.enabled ? themePalette.text : themePalette.muted
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: closeHover
                    anchors.fill: parent
                    enabled: closeButton.enabled
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: wallpaperValidationController.close()
                }
            }
        }
    }
}
