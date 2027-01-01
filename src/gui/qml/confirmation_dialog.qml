// Themed confirmation dialog.
// Context: dialogController (title/messageText/subject/confirmText/cancelText/
// destructive/iconUrl/cancelVisible/confirmVisible), themePalette.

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
    Keys.onReturnPressed: (event) => {
        dialogController.accept()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Image {
                id: icon
                visible: dialogController.iconUrl.length > 0
                source: dialogController.iconUrl
                Layout.preferredWidth: 30
                Layout.preferredHeight: 30
                Layout.alignment: Qt.AlignTop
                fillMode: Image.PreserveAspectFit
                sourceSize.width: 30
                sourceSize.height: 30
            }

            Text {
                Layout.fillWidth: true
                text: dialogController.title
                color: themePalette.text
                font.pixelSize: 20
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: themePalette.card
            radius: 14
            border.width: 1
            border.color: themePalette.border

            ScrollView {
                id: scroll
                anchors.fill: parent
                anchors.margins: 16
                clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical: AppScrollBar {
                    parent: scroll
                    x: scroll.width - width
                    y: scroll.topPadding
                    height: scroll.availableHeight
                }

                ColumnLayout {
                    width: scroll.availableWidth
                    spacing: 8

                    Text {
                        visible: dialogController.subject.length > 0
                        Layout.fillWidth: true
                        text: dialogController.subject
                        color: themePalette.text
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                    }

                    Text {
                        Layout.fillWidth: true
                        text: dialogController.messageText
                        color: themePalette.text
                        font.pixelSize: 14
                        wrapMode: Text.WordWrap
                        textFormat: Text.PlainText
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Rectangle {
                visible: dialogController.cancelVisible
                Layout.fillWidth: true
                Layout.minimumHeight: 48
                Layout.preferredHeight: Math.max(48, cancelLabel.implicitHeight + 20)
                radius: 14
                color: cancelHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: cancelLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 20)
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    text: dialogController.cancelText
                    color: themePalette.text
                    font.pixelSize: 15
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

            Rectangle {
                visible: dialogController.confirmVisible
                Layout.fillWidth: true
                Layout.minimumHeight: 48
                Layout.preferredHeight: Math.max(48, confirmLabel.implicitHeight + 20)
                radius: 14
                color: confirmHover.containsMouse
                       ? (dialogController.destructive
                          ? themePalette.error
                          : themePalette.accentHover)
                       : (dialogController.destructive
                          ? themePalette.error
                          : themePalette.accent)

                Text {
                    id: confirmLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 20)
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                    maximumLineCount: 2
                    text: dialogController.confirmText
                    color: dialogController.destructive
                           ? "white" : themePalette.onAccent
                    font.pixelSize: 15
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

    Component.onCompleted: forceActiveFocus()
}
