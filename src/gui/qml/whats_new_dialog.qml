// What's New window shown after an update.
// whatsNewController comes from src/gui/dialogs/whats_new.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 18

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Image {
                source: qmlIcons.url(":/icon/star-fill.svg", themePalette.text, 28)
                sourceSize.width: 30
                sourceSize.height: 30
                Layout.preferredWidth: 30
                Layout.preferredHeight: 30
                fillMode: Image.PreserveAspectFit
            }

            Text {
                Layout.fillWidth: true
                text: whatsNewController.heading
                color: themePalette.text
                font.pixelSize: 20
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }
        }

        ScrollView {
            id: whatsNewScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical: AppScrollBar {
                parent: whatsNewScroll
                x: whatsNewScroll.width - width
                y: whatsNewScroll.topPadding
                height: whatsNewScroll.availableHeight
            }

            Rectangle {
                width: parent.width
                implicitHeight: body.implicitHeight + 32
                radius: 16
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                ColumnLayout {
                    id: body
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 16
                    spacing: 8

                    Repeater {
                        model: whatsNewController.blocks
                        delegate: Text {
                            required property var modelData
                            Layout.fillWidth: true
                            text: modelData.text
                            color: modelData.head
                                   ? themePalette.text : themePalette.muted
                            font.pixelSize: modelData.head ? 15 : 13
                            font.weight: modelData.head
                                        ? Font.DemiBold : Font.Normal
                            wrapMode: Text.WordWrap
                        }
                    }

                    Repeater {
                        model: whatsNewController.media
                        delegate: Item {
                            required property var modelData
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: modelData.width
                            Layout.preferredHeight: modelData.height

                            AnimatedImage {
                                visible: modelData.animated
                                anchors.fill: parent
                                source: modelData.animated ? modelData.source : ""
                                fillMode: Image.PreserveAspectFit
                                playing: true
                            }
                            Image {
                                visible: !modelData.animated
                                anchors.fill: parent
                                source: modelData.animated ? "" : modelData.source
                                fillMode: Image.PreserveAspectFit
                                smooth: true
                            }
                        }
                    }
                }
            }
        }

        Rectangle {
            id: continueButton
            Layout.fillWidth: true
            Layout.preferredHeight: 48
            radius: 14
            color: continueArea.containsMouse
                   ? themePalette.accentHover : themePalette.accent

            Text {
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: whatsNewController.continueLabel
                color: themePalette.onAccent
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: continueArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: whatsNewController.accept()
            }
        }
    }

    Keys.onReturnPressed: whatsNewController.accept()
    Keys.onEscapePressed: whatsNewController.accept()
    Component.onCompleted: forceActiveFocus()
}
