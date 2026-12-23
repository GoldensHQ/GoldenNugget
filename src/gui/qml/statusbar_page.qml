// Status Bar page chrome plus the shared control list.
// Context properties set by src/gui/ios/statusbar_qml.py:
//   statusbarController (master switch), controlModel, themePalette,
//   iconVersion, emptyHint and the guide* strings.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        spacing: 0

        ColumnLayout {
            Layout.fillWidth: true
            Layout.leftMargin: 16
            Layout.rightMargin: 16
            Layout.topMargin: 16
            spacing: 10

            // ----- master switch card -----
            Rectangle {
                Layout.fillWidth: true
                height: masterRow.implicitHeight + 24
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                RowLayout {
                    id: masterRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 12

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 4

                        Text {
                            Layout.fillWidth: true
                            text: statusbarController.masterTitle
                            color: themePalette.text
                            font.pixelSize: 15
                            wrapMode: Text.WordWrap
                        }

                        Text {
                            Layout.fillWidth: true
                            text: statusbarController.masterDetail
                            color: themePalette.muted
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                    }

                    Rectangle {
                        id: masterSwitch
                        Layout.preferredWidth: 44
                        Layout.preferredHeight: 26
                        radius: 13
                        color: statusbarController.masterEnabled
                               ? themePalette.accent : themePalette.track

                        Rectangle {
                            width: 22
                            height: 22
                            radius: 11
                            y: 2
                            x: statusbarController.masterEnabled ? 20 : 2
                            color: "#ffffff"

                            Behavior on x {
                                NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: statusbarController.setMasterEnabled(
                                           !statusbarController.masterEnabled)
                        }
                    }
                }
            }
        }

        // ----- shared virtualized list (control_list.qml) -----
        Loader {
            id: controlLoader
            objectName: "controlLoader"
            Layout.fillWidth: true
            Layout.fillHeight: true
            source: "control_list.qml"
        }
    }
}
