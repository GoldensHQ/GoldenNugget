// Shared virtualized list for the Daemons and Status Bar pages.
// Data comes from ControlListModel (themePalette / emptyHint / guide* /
// iconVersion are context properties set by src/gui/ios/control_list_view.py).
// Row kinds: 0 = category header, 1 = control card, 2 = note.

import QtQuick

Item {
    id: root

    // Set from Python (the shared header's category pills): scrolls the list
    // so the category header at this row sits at the top.
    property int jumpTarget: -1
    onJumpTargetChanged: {
        if (jumpTarget < 0 || jumpTarget >= list.count)
            return
        list.positionViewAtIndex(jumpTarget, ListView.Beginning)
        jumpTarget = -1
    }

    ListView {
        id: list
        objectName: "controlList"
        anchors.fill: parent
        anchors.rightMargin: 8
        clip: true
        model: controlModel
        spacing: 0
        reuseItems: true
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 600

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

        // The information card is part of the list, so it scrolls away with
        // the rows instead of staying pinned above them.
        header: Item {
            id: guideHeader
            width: list.width
            height: guideTitle.length > 0 ? guideCard.y + guideCard.height + 8 : 0

            Rectangle {
                id: guideCard
                visible: guideTitle.length > 0
                x: 8
                y: 8
                width: parent.width - 16
                height: guideRow.implicitHeight + 32
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Row {
                    id: guideRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 16
                    height: implicitHeight
                    spacing: 16

                    Column {
                        id: guideDetails
                        width: guideRow.width - guideCounts.width - 33
                        spacing: 7

                        Text {
                            text: guideTitle
                            color: themePalette.text
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                        }
                        Text {
                            width: guideDetails.width
                            text: guideDescription
                            color: themePalette.muted
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                        Row {
                            spacing: 18
                            Row {
                                spacing: 7
                                Image {
                                    width: 20
                                    height: 20
                                    source: "image://tweakicon/star?v=" + iconVersion
                                    sourceSize.width: 20
                                    sourceSize.height: 20
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: guideFavorite
                                    color: themePalette.muted
                                    font.pixelSize: 12
                                }
                            }
                            Row {
                                spacing: 7
                                Image {
                                    width: 20
                                    height: 20
                                    source: "image://tweakicon/info?v=" + iconVersion
                                    sourceSize.width: 20
                                    sourceSize.height: 20
                                }
                                Text {
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: guideCautions
                                    color: themePalette.muted
                                    font.pixelSize: 12
                                }
                            }
                        }
                    }

                    Rectangle {
                        width: 1
                        height: guideDetails.height
                        color: themePalette.border
                    }

                    Column {
                        id: guideCounts
                        width: 110
                        spacing: 8

                        Text {
                            text: guideEnabled
                            color: themePalette.text
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                        }
                        Rectangle {
                            width: guideCounts.width
                            height: 1
                            color: themePalette.border
                        }
                        Text {
                            text: guideDisabled
                            color: themePalette.muted
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                        }
                    }
                }
            }
        }

        delegate: Item {
            id: rowItem
            width: ListView.view ? ListView.view.width : 0
            height: rowType === 0
                    ? 40
                    : rowType === 2
                      ? noteBlock.height + 12
                      : card.height + 8

            // ----- category header -----
            Item {
                id: headerBlock
                visible: rowType === 0
                width: parent.width
                height: 40

                Text {
                    anchors.left: parent.left
                    anchors.leftMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 160
                    text: rowTitle
                    color: themePalette.muted
                    font.pixelSize: 12
                    font.letterSpacing: 0.7
                    font.capitalization: Font.AllUppercase
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Text {
                    anchors.right: parent.right
                    anchors.rightMargin: 14
                    anchors.verticalCenter: parent.verticalCenter
                    text: rowSubtitle
                    color: themePalette.muted
                    font.pixelSize: 11
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: themePalette.border
                }
            }

            // ----- note -----
            Text {
                id: noteBlock
                visible: rowType === 2
                x: 14
                width: parent.width - 28
                text: rowTitle
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            // ----- control card -----
            Rectangle {
                id: card
                visible: rowType === 1
                x: 8
                width: parent.width - 16
                height: cardRow.implicitHeight + 20
                radius: 14
                color: themePalette.card
                border.width: rowChecked ? 1 : 0
                border.color: themePalette.accent
                opacity: rowEnabled ? 1.0 : 0.55

                MouseArea {
                    anchors.fill: parent
                    z: -1
                    enabled: rowEnabled && showToggle && controlModel.wholeCardToggle
                    cursorShape: Qt.PointingHandCursor
                    onClicked: controlModel.toggle(index, !rowChecked)
                }

                Row {
                    id: cardRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 14
                    anchors.rightMargin: 8
                    spacing: 8

                    Column {
                        id: textBlock
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.max(60, card.width - 30 - controls.width - 8)
                        spacing: 3

                        Row {
                            spacing: 6
                            Text {
                                text: rowTitle
                                color: themePalette.text
                                font.pixelSize: 14
                                wrapMode: Text.WordWrap
                                width: Math.min(implicitWidth, textBlock.width - 44)
                            }
                            Rectangle {
                                visible: rowNew
                                width: newText.implicitWidth + 10
                                height: 18
                                radius: 4
                                color: themePalette.badge
                                Text {
                                    id: newText
                                    anchors.centerIn: parent
                                    text: "NEW"
                                    color: "#ffffff"
                                    font.pixelSize: 9
                                    font.bold: true
                                }
                            }
                        }
                        Text {
                            visible: rowSubtitle.length > 0
                            text: rowSubtitle
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            width: textBlock.width
                        }
                        Text {
                            visible: rowNote.length > 0
                            text: rowNote
                            color: noteError ? themePalette.error : themePalette.muted
                            font.pixelSize: 11
                            font.weight: noteError ? Font.DemiBold : Font.Normal
                            wrapMode: Text.WordWrap
                            width: textBlock.width
                        }
                    }

                    Row {
                        id: controls
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2

                        Rectangle {
                            id: valueChip
                            visible: showEdit
                            width: Math.min(130, valueText.implicitWidth + 18)
                            height: 30
                            radius: 8
                            color: themePalette.chip
                            opacity: (rowEnabled && chipEnabled) ? 1.0 : 0.5
                            anchors.verticalCenter: parent.verticalCenter

                            Text {
                                id: valueText
                                anchors.centerIn: parent
                                width: parent.width - 12
                                text: rowValue
                                color: themePalette.text
                                font.pixelSize: 12
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                            }
                            MouseArea {
                                anchors.fill: parent
                                enabled: rowEnabled && chipEnabled
                                cursorShape: Qt.PointingHandCursor
                                onClicked: controlModel.edit(index)
                            }
                        }

                        Item {
                            width: 32
                            height: 32
                            visible: showFavorite
                            anchors.verticalCenter: parent.verticalCenter
                            Image {
                                anchors.centerIn: parent
                                width: 20
                                height: 20
                                source: (rowFavorite ? "image://tweakicon/star-fill"
                                                     : "image://tweakicon/star")
                                        + "?v=" + iconVersion
                                sourceSize.width: 20
                                sourceSize.height: 20
                            }
                            MouseArea {
                                anchors.fill: parent
                                enabled: rowEnabled
                                cursorShape: Qt.PointingHandCursor
                                onClicked: controlModel.favorite(index)
                            }
                        }

                        Item {
                            width: 32
                            height: 32
                            visible: showInfo
                            anchors.verticalCenter: parent.verticalCenter
                            Image {
                                anchors.centerIn: parent
                                width: 19
                                height: 19
                                source: "image://tweakicon/info?v=" + iconVersion
                                sourceSize.width: 19
                                sourceSize.height: 19
                            }
                            MouseArea {
                                anchors.fill: parent
                                enabled: rowEnabled
                                cursorShape: Qt.PointingHandCursor
                                onClicked: controlModel.info(index)
                            }
                        }

                        Rectangle {
                            id: toggle
                            visible: showToggle
                            width: 44
                            height: 26
                            radius: 13
                            anchors.verticalCenter: parent.verticalCenter
                            color: rowChecked ? themePalette.accent : themePalette.track
                            opacity: rowEnabled ? 1.0 : 0.4

                            Rectangle {
                                width: 22
                                height: 22
                                radius: 11
                                y: 2
                                x: rowChecked ? 20 : 2
                                color: "#ffffff"
                                Behavior on x {
                                    NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
                                }
                            }
                            MouseArea {
                                anchors.fill: parent
                                enabled: rowEnabled
                                cursorShape: Qt.PointingHandCursor
                                onClicked: controlModel.toggle(index, !rowChecked)
                            }
                        }
                    }
                }
            }
        }
    }

    // ----- slim scroll indicator -----
    Rectangle {
        visible: list.contentHeight > list.height + 2
        anchors.right: parent.right
        anchors.rightMargin: 1
        width: 4
        radius: 2
        color: themePalette.track
        height: Math.max(40, list.height * list.height / Math.max(1, list.contentHeight))
        y: (list.height - height) * (list.contentY / Math.max(1, list.contentHeight - list.height))
    }

    Text {
        visible: list.count === 0
        anchors.centerIn: parent
        width: parent.width - 60
        text: emptyHint
        color: themePalette.muted
        font.pixelSize: 13
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
    }
}
