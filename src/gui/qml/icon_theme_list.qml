// Virtualized list of icon themes (one card per themed app).
// Data comes from IconThemeListModel (iconThemeModel / themePalette /
// emptyHint / iconVersion are context properties set by
// src/gui/ios/icon_themes_qml.py).
// Roles: rowKey (bundle id), rowTitle (bundle id), rowSubtitle (label),
// hasIcon (false draws "?").

import QtQuick

Item {
    id: root

    ListView {
        id: list
        objectName: "iconThemeList"
        anchors.fill: parent
        anchors.rightMargin: 8
        clip: true
        model: iconThemeModel
        spacing: 0
        reuseItems: true
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 400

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
            width: ListView.view ? ListView.view.width : 0
            height: card.height + 8

            // ----- theme card -----
            Rectangle {
                id: card
                x: 8
                width: parent.width - 16
                height: Math.max(76, cardRow.implicitHeight + 20)
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Row {
                    id: cardRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 14
                    anchors.rightMargin: 12
                    spacing: 12

                    Rectangle {
                        id: iconBox
                        width: 56
                        height: 56
                        radius: 12
                        color: themePalette.chip
                        anchors.verticalCenter: parent.verticalCenter

                        Image {
                            anchors.centerIn: parent
                            width: 52
                            height: 52
                            fillMode: Image.PreserveAspectFit
                            cache: false
                            sourceSize.width: 52
                            sourceSize.height: 52
                            source: hasIcon
                                    ? "image://icontheme/" + rowKey + "?v=" + iconVersion
                                    : ""
                        }
                        Text {
                            visible: !hasIcon
                            anchors.centerIn: parent
                            text: "?"
                            color: themePalette.muted
                            font.pixelSize: 20
                        }
                    }

                    Column {
                        id: textBlock
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.max(60, card.width - 30 - deleteButton.width - 56 - 12)
                        spacing: 2

                        Text {
                            text: rowTitle
                            color: themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                            width: textBlock.width
                        }
                        Text {
                            text: rowSubtitle
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            width: textBlock.width
                        }
                    }

                    Item {
                        id: deleteButton
                        width: 32
                        height: 32
                        anchors.verticalCenter: parent.verticalCenter

                        property bool hovered: false

                        Rectangle {
                            anchors.fill: parent
                            radius: 12
                            color: deleteButton.hovered ? themePalette.error
                                                        : themePalette.surfaceHover
                        }
                        Image {
                            anchors.centerIn: parent
                            width: 18
                            height: 18
                            cache: false
                            sourceSize.width: 18
                            sourceSize.height: 18
                            source: "image://icontheme/"
                                    + (deleteButton.hovered ? "trash-hover" : "trash")
                                    + "?v=" + iconVersion
                        }
                        MouseArea {
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onEntered: deleteButton.hovered = true
                            onExited: deleteButton.hovered = false
                            onClicked: iconThemeModel.remove(index)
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
        font.pixelSize: 14
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
    }
}
