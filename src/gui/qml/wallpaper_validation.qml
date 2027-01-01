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
            radius: 10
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
                ScrollBar.vertical: AppScrollBar {
                    parent: scroll
                    x: scroll.width - width
                    y: scroll.topPadding
                    height: scroll.availableHeight
                }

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

            Rectangle {
                id: saveButton
                width: saveLabel.implicitWidth + 32
                height: 42
                radius: 12
                enabled: wallpaperValidationController.saveEnabled
                opacity: saveButton.enabled ? 1.0 : 0.5
                color: saveHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: saveLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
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

            Rectangle {
                id: closeButton
                width: closeLabel.implicitWidth + 32
                height: 42
                radius: 12
                enabled: wallpaperValidationController.closeEnabled
                opacity: closeButton.enabled ? 1.0 : 0.5
                color: closeHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: closeLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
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
