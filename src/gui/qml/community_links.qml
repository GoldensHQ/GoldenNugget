// Home header community cards: selected counts + Discord / GitHub links.
// linksController comes from src/gui/ios/support_panel.py.

import QtQuick
import QtQuick.Layouts

Item {
    id: root

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Repeater {
                model: linksController.counts
                delegate: Rectangle {
                    id: countCard
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    Layout.preferredHeight: 80
                    radius: 16
                    color: themePalette.card
                    border.width: 1
                    border.color: themePalette.border

                    ColumnLayout {
                        anchors.centerIn: parent
                        width: countCard.width - 20
                        spacing: 4

                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: countCard.modelData.value
                            color: themePalette.accent
                            font.pixelSize: 26
                            font.weight: Font.Bold
                        }
                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: countCard.modelData.caption
                            color: themePalette.muted
                            font.pixelSize: 12
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: countCard.modelData.tooltip.length > 0
                                     ? Qt.WhatsThisCursor : Qt.ArrowCursor
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Repeater {
                model: linksController.links
                delegate: Rectangle {
                    id: linkCard
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    Layout.preferredHeight: 80
                    radius: 16
                    color: linkArea.containsMouse
                           ? themePalette.surfaceHover : themePalette.card
                    border.width: 1
                    border.color: themePalette.border

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.margins: 10
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true

                            Item { Layout.fillWidth: true }

                            Image {
                                Layout.alignment: Qt.AlignHCenter
                                source: qmlIcons.url(
                                            linkCard.modelData.iconPath,
                                            linkCard.modelData.iconPath.indexOf('discord') >= 0
                                                ? '#5865F2' : themePalette.text,
                                            24)
                                sourceSize.width: 24
                                sourceSize.height: 24
                                Layout.preferredWidth: 26
                                Layout.preferredHeight: 26
                                fillMode: Image.PreserveAspectFit
                            }

                            Item { Layout.fillWidth: true }

                            Text {
                                text: "↗"
                                color: themePalette.muted
                                font.pixelSize: 15
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: linkCard.modelData.title
                            color: themePalette.text
                            font.pixelSize: 12
                            font.weight: Font.Medium
                            wrapMode: Text.WordWrap
                        }
                    }

                    MouseArea {
                        id: linkArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: linksController.open(linkCard.modelData.url)
                    }
                }
            }
        }
    }
}
