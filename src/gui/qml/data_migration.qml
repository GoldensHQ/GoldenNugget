// Installer-style "move your data" window.
// Context properties set by src/gui/dialogs/data_migration.py:
//   themePalette, migrationController, titleText, subtitleText,
//   leftIconSource (desaturated icon), rightIconSource (colour icon).

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 28
        anchors.rightMargin: 28
        anchors.topMargin: 24
        anchors.bottomMargin: 22
        spacing: 10

        Text {
            Layout.fillWidth: true
            text: titleText
            color: themePalette.text
            font.pixelSize: 20
            font.weight: Font.DemiBold
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            text: subtitleText
            color: themePalette.muted
            font.pixelSize: 13
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
        }

        Item { Layout.preferredHeight: 12 }

        RowLayout {
            Layout.fillWidth: true
            spacing: 18

            Image {
                Layout.preferredWidth: 104
                Layout.preferredHeight: 104
                source: leftIconSource
                fillMode: Image.PreserveAspectFit
                sourceSize.width: 104
                sourceSize.height: 104
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignVCenter
                spacing: 10

                ProgressBar {
                    Layout.fillWidth: true
                    implicitHeight: 10
                    from: 0
                    to: migrationController.progressMax
                    value: migrationController.progressValue

                    background: Rectangle {
                        implicitHeight: 10
                        radius: 5
                        color: themePalette.chip
                    }
                    contentItem: Item {
                        Rectangle {
                            width: migrationController.progressMax > 0
                                   ? parent.width * (migrationController.progressValue
                                                     / migrationController.progressMax)
                                   : 0
                            height: parent.height
                            radius: 5
                            color: themePalette.accent
                        }
                    }
                }

                Rectangle {
                    Layout.alignment: Qt.AlignHCenter
                    Layout.minimumWidth: 220
                    Layout.preferredWidth: 220
                    Layout.preferredHeight: 44
                    radius: 12
                    enabled: migrationController.buttonEnabled
                    opacity: enabled ? 1.0 : 0.6
                    color: migrateHover.containsMouse && enabled
                           ? themePalette.accentHover : themePalette.accent

                    Text {
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: migrationController.buttonText
                        color: themePalette.onAccent
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: migrateHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: migrationController.startMigration()
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: migrationController.statusText
                    color: themePalette.muted
                    font.pixelSize: 13
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                }
            }

            Image {
                Layout.preferredWidth: 104
                Layout.preferredHeight: 104
                source: rightIconSource
                fillMode: Image.PreserveAspectFit
                sourceSize.width: 104
                sourceSize.height: 104
            }
        }

        Item { Layout.fillHeight: true }
    }
}
