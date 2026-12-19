// Supervision page, drawn from SupervisionListModel.
// themePalette / bottomInset are context properties set by
// src/gui/ios/supervision_qml.py; supervisionController answers the actions.
// Row kinds: 0 section, 1 note, 2 switch, 3 value + mini buttons.

import QtQuick

Item {
    id: root

    ListView {
        id: list
        objectName: "supervisionList"
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        clip: true
        model: supervisionModel
        spacing: 0
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 400

        footer: Item {
            width: list.width
            height: bottomInset
        }

        // One wheel notch scrolls further than the stock Flickable step.
        WheelHandler {
            onWheel: (event) => {
                const delta = event.pixelDelta.y !== 0
                              ? event.pixelDelta.y
                              : event.angleDelta.y * 2
                list.contentY = Math.max(0, Math.min(
                    list.contentHeight - list.height, list.contentY - delta))
            }
        }

        delegate: Item {
            id: rowItem
            width: ListView.view ? ListView.view.width : 0
            height: rowType === 0
                    ? sectionHeader.height
                    : rowType === 1
                      ? noteText.height + 10
                      : card.height + 8

            property bool localChecked: rowChecked

            // ----- section header -----
            Item {
                id: sectionHeader
                visible: rowType === 0
                width: parent.width
                height: 40

                Text {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
                    text: rowTitle
                    color: themePalette.muted
                    font.pixelSize: 12
                    font.letterSpacing: 0.7
                    font.capitalization: Font.AllUppercase
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: themePalette.border
                }
            }

            // ----- plain note -----
            Text {
                id: noteText
                visible: rowType === 1
                width: parent.width
                text: rowTitle
                color: themePalette.muted
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }

            // ----- card (switch / value rows) -----
            Rectangle {
                id: card
                visible: rowType === 2 || rowType === 3
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                height: cardRow.implicitHeight + 24
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border
                opacity: rowEnabled ? 1.0 : 0.55

                Row {
                    id: cardRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 12
                    spacing: 10

                    Text {
                        id: titleText
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.max(40, parent.width - controls.width
                               - (controls.width > 0 ? 10 : 0))
                        text: rowTitle
                        color: themePalette.text
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                    }

                    Row {
                        id: controls
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 8

                        // current organization name
                        Text {
                            visible: rowType === 3
                            anchors.verticalCenter: parent.verticalCenter
                            width: Math.min(implicitWidth, 180)
                            text: rowValue
                            color: themePalette.muted
                            font.pixelSize: 13
                            elide: Text.ElideRight
                            horizontalAlignment: Text.AlignRight
                        }

                        // mini buttons ("Edit")
                        Repeater {
                            model: rowButtons
                            delegate: Rectangle {
                                width: buttonText.implicitWidth + 22
                                height: 30
                                radius: 8
                                color: themePalette.chip
                                anchors.verticalCenter: parent.verticalCenter
                                Text {
                                    id: buttonText
                                    anchors.centerIn: parent
                                    text: modelData
                                    color: themePalette.text
                                    font.pixelSize: 12
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: rowEnabled
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: supervisionController.button(rowKey, index)
                                }
                            }
                        }

                        // switch
                        Rectangle {
                            id: switchTrack
                            visible: rowType === 2
                            width: 44
                            height: 26
                            radius: 13
                            anchors.verticalCenter: parent.verticalCenter
                            color: rowItem.localChecked
                                   ? themePalette.accent : themePalette.track

                            Rectangle {
                                width: 22
                                height: 22
                                radius: 11
                                y: 2
                                x: rowItem.localChecked ? 20 : 2
                                color: "#ffffff"
                                Behavior on x {
                                    NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
                                }
                            }
                            MouseArea {
                                objectName: "supervisionSwitch"
                                anchors.fill: parent
                                enabled: rowEnabled
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    rowItem.localChecked = !rowItem.localChecked
                                    supervisionController.toggle(
                                        rowKey, rowItem.localChecked)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
