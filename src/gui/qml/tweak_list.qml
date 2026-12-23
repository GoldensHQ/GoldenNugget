// Tweaks page: one virtualized list instead of ~350 QWidget cards.
// Data comes from TweakListModel (themePalette / emptyHint / iconVersion /
// filterOptions are context properties set by src/gui/ios/tweaks_qml.py).

import QtQuick
import QtQuick.Controls 2.15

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

    // ----- search + filter toolbar (page chrome, drawn in QML) -----
    Item {
        id: toolbar
        width: parent.width
        height: toolbarColumn.height + 24

        Column {
            id: toolbarColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            anchors.topMargin: 16
            spacing: 8

            TextField {
                id: searchField
                width: parent.width
                height: 36
                placeholderText: searchPlaceholder
                placeholderTextColor: themePalette.muted
                color: themePalette.text
                font.pixelSize: 14
                selectByMouse: true
                Accessible.name: searchPlaceholder
                background: Rectangle {
                    color: themePalette.input
                    radius: 10
                    border.width: 1
                    border.color: searchField.activeFocus
                                  ? themePalette.accent : themePalette.border
                }
                onTextChanged: searchTimer.restart()
            }

            SegmentedFilter {
                width: parent.width
                model: filterOptions
                valueRole: "mode"
                currentValue: tweakController.filterMode
                onActivated: function (index, value) {
                    tweakController.setFilter(value)
                }
            }
        }

        // Same 100 ms debounce the old IOSSearchField applied.
        Timer {
            id: searchTimer
            interval: 100
            onTriggered: tweakController.search(searchField.text)
        }
    }

    ListView {
        id: list
        objectName: "tweakList"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: toolbar.bottom
        anchors.bottom: parent.bottom
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        clip: true
        model: tweakModel
        spacing: 0
        reuseItems: true
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 800

        // One wheel notch scrolls further than the stock Flickable step.
        SmoothWheel {
            flickable: list
        }

        footer: Item {
            width: list.width
            height: bottomInset
        }

        // "Tweaks Information": part of the list, so it scrolls away with the
        // rows instead of staying pinned above them.
        header: Item {
            id: guideHeader
            width: list.width
            height: guideCard.y + guideCard.height + 8

            Rectangle {
                id: guideCard
                x: 0
                y: 8
                width: parent.width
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
            height: rowType === 0 ? headerBlock.height : card.height + 8

            // ----- category header -----
            Item {
                id: headerBlock
                visible: rowType === 0
                width: parent.width
                height: 40

                Text {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width - 140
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

            // ----- tweak card -----
            Rectangle {
                id: card
                visible: rowType === 1
                x: 0
                width: parent.width
                height: cardRow.implicitHeight + 20
                radius: 14
                color: themePalette.card
                border.width: rowChecked ? 1 : 0
                border.color: themePalette.accent

                MouseArea {
                    anchors.fill: parent
                    z: -1
                    enabled: rowEnabled === true && tweakModel.wholeCardToggle
                    cursorShape: Qt.PointingHandCursor
                    onClicked: tweakModel.toggle(index, !rowChecked)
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
                    }

                    Row {
                        id: controls
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2

                        Rectangle {
                            id: valueChip
                            visible: rowEditable
                            width: Math.min(120, valueText.implicitWidth + 18)
                            height: 30
                            radius: 8
                            color: themePalette.chip
                            opacity: rowEnabled ? 1.0 : 0.5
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
                                enabled: rowEnabled
                                cursorShape: Qt.PointingHandCursor
                                onClicked: tweakModel.edit(index)
                            }
                        }

                        Item {
                            width: 32
                            height: 32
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
                                cursorShape: Qt.PointingHandCursor
                                onClicked: tweakModel.favorite(index)
                            }
                        }

                        Item {
                            width: 32
                            height: 32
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
                                cursorShape: Qt.PointingHandCursor
                                onClicked: tweakModel.info(index)
                            }
                        }

                        Rectangle {
                            id: toggle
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
                                onClicked: tweakModel.toggle(index, !rowChecked)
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
        anchors.centerIn: list
        width: parent.width - 60
        text: emptyHint
        color: themePalette.muted
        font.pixelSize: 13
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
    }
}
