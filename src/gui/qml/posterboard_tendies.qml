// PosterBoard Tendies tab: one virtualized list instead of one QWidget card
// per installed wallpaper. Data comes from TendieListModel (tendieModel /
// themePalette / iconVersion / card texts are context properties set by
// src/gui/ios/posterboard_qml.py).
// Roles: rowFile (file name), rowName, rowCaption, rowConvertVisible,
// rowConvertChecked.

import QtQuick
import QtQuick.Controls

Item {
    id: root

    ListView {
        id: list
        objectName: "tendieList"
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        anchors.topMargin: 16
        clip: true
        model: tendieModel
        spacing: 0
        reuseItems: true
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 600

        ScrollBar.vertical: AppScrollBar {}

        // One wheel notch scrolls further than the stock Flickable step.
        SmoothWheel {
            flickable: list
        }

        // Fixed rows keep the order download -> wallpapers -> import for both
        // the empty and the filled state.
        header: Item {
            width: list.width
            height: downloadCard.height + 8

            Rectangle {
                id: downloadCard
                x: 0
                y: 0
                width: parent.width
                height: Math.max(88, downloadRow.implicitHeight + 24)
                radius: 14
                color: downloadHover.hovered ? themePalette.surfaceHover
                                             : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Row {
                    id: downloadRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 12

                    Rectangle {
                        width: 48
                        height: 48
                        radius: 12
                        color: themePalette.accent
                        anchors.verticalCenter: parent.verticalCenter

                        Text {
                            anchors.centerIn: parent
                            text: "\u2193"
                            color: themePalette.onAccent
                            font.pixelSize: 24
                        }
                    }

                    Column {
                        width: Math.max(60, parent.width - 48 - 12 - 26)
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2

                        Text {
                            text: downloadTitle
                            color: themePalette.text
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                            width: parent.width
                        }
                        Text {
                            text: downloadSubtitle
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            width: parent.width
                        }
                    }

                    Text {
                        text: "\u203A"
                        color: themePalette.muted
                        font.pixelSize: 24
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }

                MouseArea {
                    id: downloadHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: tendieModel.downloadWallpapers()
                }
            }
        }

        footer: Item {
            width: list.width
            height: importCard.height + 16 + bottomInset

            Rectangle {
                id: importCard
                x: 0
                y: 8
                width: parent.width
                height: Math.max(88, importRow.implicitHeight + 24)
                radius: 14
                color: importHover.hovered ? themePalette.surfaceHover
                                           : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Row {
                    id: importRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 12

                    Rectangle {
                        width: 48
                        height: 48
                        radius: 12
                        color: themePalette.chip
                        border.width: 2
                        border.color: themePalette.border
                        anchors.verticalCenter: parent.verticalCenter

                        Text {
                            anchors.centerIn: parent
                            text: "+"
                            color: themePalette.accent
                            font.pixelSize: 24
                        }
                    }

                    Column {
                        width: Math.max(60, parent.width - 48 - 12 - 26)
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2

                        Text {
                            text: importTitle
                            color: themePalette.text
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                            width: parent.width
                        }
                        Text {
                            text: importSubtitle
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            width: parent.width
                        }
                    }

                    Text {
                        text: "\u203A"
                        color: themePalette.muted
                        font.pixelSize: 24
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }

                MouseArea {
                    id: importHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: tendieModel.importFiles()
                }
            }
        }

        delegate: Item {
            id: rowItem
            width: ListView.view ? ListView.view.width : 0
            height: card.height + 8

            Rectangle {
                id: card
                x: 0
                width: parent.width
                height: Math.max(72, cardRow.implicitHeight + 16)
                radius: 14
                color: hover.hovered ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                MouseArea {
                    id: hover
                    anchors.fill: parent
                    hoverEnabled: true
                    acceptedButtons: Qt.NoButton
                }

                Row {
                    id: cardRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 12
                    anchors.rightMargin: 8
                    spacing: 10

                    Rectangle {
                        id: thumb
                        width: 48
                        height: 48
                        radius: 8
                        color: themePalette.chip
                        clip: true
                        anchors.verticalCenter: parent.verticalCenter

                        Image {
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectCrop
                            cache: false
                            // The pbwall source is a Python image provider:
                            // async loading runs it on the pixmap reader
                            // thread and deadlocks against the GUI thread's
                            // GIL (see ThemedIconProvider).
                            source: rowFile.length > 0
                                    ? "image://pbwall/" + encodeURIComponent(rowFile)
                                      + "?v=" + iconVersion
                                    : ""
                        }
                    }

                    Column {
                        id: textBlock
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.max(60, card.width - 24 - 48 - 10 - controls.width - 8)
                        spacing: 2

                        Text {
                            text: rowName
                            color: themePalette.text
                            font.pixelSize: 15
                            elide: Text.ElideRight
                            width: textBlock.width
                        }
                        Text {
                            text: rowCaption
                            color: themePalette.muted
                            font.pixelSize: 12
                            elide: Text.ElideRight
                            width: textBlock.width
                        }
                    }

                    Row {
                        id: controls
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 2

                        Row {
                            visible: rowConvertVisible
                            spacing: 8
                            anchors.verticalCenter: parent.verticalCenter

                            Text {
                                text: convertLabel
                                color: themePalette.muted
                                font.pixelSize: 12
                                anchors.verticalCenter: parent.verticalCenter
                            }
                            Rectangle {
                                id: convertSwitch
                                width: 44
                                height: 26
                                radius: 13
                                anchors.verticalCenter: parent.verticalCenter
                                color: rowConvertChecked ? themePalette.accent
                                                         : themePalette.track

                                Rectangle {
                                    width: 22
                                    height: 22
                                    radius: 11
                                    y: 2
                                    x: rowConvertChecked ? 20 : 2
                                    color: "#ffffff"
                                    Behavior on x {
                                        NumberAnimation {
                                            duration: 120
                                            easing.type: Easing.OutCubic
                                        }
                                    }
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: tendieModel.convert(index, !rowConvertChecked)
                                }
                            }
                        }

                        Rectangle {
                            id: checkButton
                            width: checkText.implicitWidth + 20
                            height: 32
                            radius: 8
                            color: checkArea.hovered ? themePalette.surfaceHover
                                                     : themePalette.chip
                            anchors.verticalCenter: parent.verticalCenter

                            Text {
                                id: checkText
                                anchors.centerIn: parent
                                width: Math.max(0, parent.width - 16)
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: checkLabel
                                color: themePalette.text
                                font.pixelSize: 12
                            }
                            MouseArea {
                                id: checkArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: tendieModel.check(index)
                            }
                        }

                        Item {
                            id: previewButton
                            width: 34
                            height: 34
                            anchors.verticalCenter: parent.verticalCenter

                            Rectangle {
                                anchors.fill: parent
                                radius: 10
                                color: previewArea.hovered ? themePalette.surfaceHover
                                                           : themePalette.chip
                            }
                            Image {
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                cache: false
                                sourceSize.width: 18
                                sourceSize.height: 18
                                source: "image://pbwall/wallpaper?v=" + iconVersion
                            }
                            MouseArea {
                                id: previewArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: tendieModel.preview(index)
                            }
                        }

                        Item {
                            id: deleteButton
                            width: 34
                            height: 34
                            anchors.verticalCenter: parent.verticalCenter

                            Rectangle {
                                anchors.fill: parent
                                radius: 10
                                color: deleteArea.hovered ? themePalette.error
                                                          : themePalette.chip
                            }
                            Image {
                                anchors.centerIn: parent
                                width: 18
                                height: 18
                                cache: false
                                sourceSize.width: 18
                                sourceSize.height: 18
                                source: "image://pbwall/trash?v=" + iconVersion
                            }
                            MouseArea {
                                id: deleteArea
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: tendieModel.remove(index)
                            }
                        }
                    }
                }
            }
        }
    }

}
