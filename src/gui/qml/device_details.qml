// Compact device metrics beside the selected device preview.
// detailsController comes from src/gui/ios/device_details.py.

import QtQuick
import QtQuick.Layouts

Item {
    id: root
    implicitHeight: column.implicitHeight

    ColumnLayout {
        id: column
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            spacing: 5

            Image {
                source: qmlIcons.url(":/icon/hdd.svg", themePalette.muted, 13)
                sourceSize.width: 13
                sourceSize.height: 13
                Layout.preferredWidth: 13
                Layout.preferredHeight: 13
                fillMode: Image.PreserveAspectFit
            }

            Text {
                text: detailsController.storageText
                color: themePalette.muted
                font.pixelSize: 13
            }

            Rectangle {
                Layout.preferredWidth: 72
                Layout.preferredHeight: 6
                radius: 3
                color: themePalette.border

                Rectangle {
                    width: parent.width * Math.max(0, Math.min(100, detailsController.storageValue)) / 100
                    height: parent.height
                    radius: 3
                    color: themePalette.accent
                }
            }

            Item { Layout.fillWidth: true }

            Rectangle {
                visible: detailsController.batteryVisible
                Layout.preferredHeight: 26
                Layout.preferredWidth: batteryRow.implicitWidth + 14
                radius: 6
                color: themePalette.card

                RowLayout {
                    id: batteryRow
                    anchors.centerIn: parent
                    spacing: 5

                    Text {
                        text: detailsController.batteryText
                        color: themePalette.muted
                        font.pixelSize: 13
                    }

                    Item {
                        Layout.preferredWidth: 40
                        Layout.preferredHeight: 20

                        Rectangle {
                            x: 0
                            y: 2
                            width: 35
                            height: 16
                            radius: 5
                            color: themePalette.chip
                            clip: true

                            Rectangle {
                                width: detailsController.batteryLevel < 0
                                       ? 0
                                       : parent.width * detailsController.batteryLevel / 100
                                height: parent.height
                                color: detailsController.lowPower
                                       ? themePalette.warning
                                       : detailsController.charging
                                         ? themePalette.success
                                         : detailsController.batteryLevel <= 20
                                           ? themePalette.error
                                           : themePalette.text
                            }

                            Text {
                                anchors.centerIn: parent
                                width: Math.max(0, parent.width - 16)
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                visible: detailsController.batteryLevel >= 0
                                text: detailsController.batteryLevel < 0
                                      ? "" : Math.round(detailsController.batteryLevel)
                                color: themePalette.text
                                font.pixelSize: 10
                                font.weight: Font.Bold
                            }
                        }

                        Rectangle {
                            x: 36
                            y: 7
                            width: 2
                            height: 6
                            color: themePalette.muted
                        }
                    }
                }
            }
        }

        Text {
            visible: detailsController.availableText.length > 0
            text: detailsController.availableText
            color: themePalette.muted
            font.pixelSize: 13
        }
    }
}
