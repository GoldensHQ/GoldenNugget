// Daemons page chrome plus the shared control list.
// Context properties set by src/gui/ios/daemons_qml.py:
//   daemonsController (search / filter / master switch),
//   controlModel, themePalette, iconVersion, emptyHint and the guide* strings.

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
            Layout.bottomMargin: 8
            spacing: 10

            // ----- search + segmented filter -----
            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                TextField {
                    id: searchField
                    Layout.fillWidth: true
                    Layout.minimumWidth: 140
                    implicitHeight: 40
                    placeholderText: daemonsController.searchPlaceholder
                    placeholderTextColor: themePalette.muted
                    color: themePalette.text
                    font.pixelSize: 14
                    selectByMouse: true
                    onTextChanged: searchTimer.restart()
                    background: Rectangle {
                        color: themePalette.input
                        radius: 10
                        border.width: 1
                        border.color: searchField.activeFocus
                                      ? themePalette.accent : themePalette.border
                    }

                    // Same 100 ms debounce the QtWidgets search field had.
                    Timer {
                        id: searchTimer
                        interval: 100
                        repeat: false
                        onTriggered: daemonsController.setSearch(searchField.text)
                    }
                }

                SegmentedFilter {
                    model: daemonsController.filterOptions
                    currentValue: daemonsController.filterMode
                    onActivated: function (index, value) {
                        daemonsController.setFilter(value)
                    }
                }
            }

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
                            text: daemonsController.masterTitle
                            color: themePalette.text
                            font.pixelSize: 15
                            wrapMode: Text.WordWrap
                        }

                        Text {
                            Layout.fillWidth: true
                            text: daemonsController.masterDetail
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
                        color: daemonsController.masterEnabled
                               ? themePalette.accent : themePalette.track

                        Rectangle {
                            width: 22
                            height: 22
                            radius: 11
                            y: 2
                            x: daemonsController.masterEnabled ? 20 : 2
                            color: "#ffffff"

                            Behavior on x {
                                NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: daemonsController.setMasterEnabled(
                                           !daemonsController.masterEnabled)
                        }
                    }
                }
            }

            Text {
                visible: daemonsController.hintVisible
                Layout.fillWidth: true
                Layout.leftMargin: 8
                Layout.rightMargin: 8
                text: daemonsController.hintText
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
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
