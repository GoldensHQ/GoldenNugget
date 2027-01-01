// Online icon-pack browser.
// packController comes from src/gui/dialogs/icon_pack_downloader.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 10

        Text {
            Layout.fillWidth: true
            text: packController.statusText
            color: themePalette.text
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        GridView {
            id: grid
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            cellWidth: 190
            cellHeight: 260
            model: packController.themes
            boundsBehavior: Flickable.StopAtBounds
            cacheBuffer: 500

            onContentYChanged: requestVisible()
            onHeightChanged: requestVisible()
            onWidthChanged: requestVisible()

            function requestVisible() {
                if (count === 0)
                    return
                const first = Math.max(0, indexAt(contentX, contentY))
                const last = Math.min(count - 1,
                    indexAt(contentX, contentY + height - 1))
                packController.updateVisible(first, Math.max(first, last))
            }

            ScrollBar.vertical: AppScrollBar {}

            delegate: Rectangle {
                id: card
                required property var modelData
                required property int index
                width: grid.cellWidth - 10
                height: grid.cellHeight - 10
                x: 4
                y: 4
                radius: 12
                color: cardHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 4

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 130
                        radius: 8
                        color: themePalette.chip
                        clip: true

                        Image {
                            anchors.centerIn: parent
                            visible: card.modelData.previewSource.length > 0
                            source: card.modelData.previewSource
                            sourceSize.width: parent.width
                            sourceSize.height: parent.height
                            fillMode: Image.PreserveAspectFit
                            asynchronous: false
                        }

                        Text {
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            visible: card.modelData.previewSource.length === 0
                            text: card.modelData.loadingText
                            color: themePalette.muted
                            font.pixelSize: 13
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: card.modelData.name
                        color: themePalette.text
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        text: card.modelData.meta
                        color: themePalette.muted
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }

                    Text {
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        visible: card.modelData.description.length > 0
                        text: card.modelData.description
                        color: themePalette.muted
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }

                    Item { Layout.fillHeight: true }
                }

                MouseArea {
                    id: cardHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: packController.choose(card.index)
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 48
            radius: 14
            color: closeArea.containsMouse
                   ? themePalette.accentHover : themePalette.accent

            Text {
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: packController.closeText
                color: themePalette.onAccent
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: closeArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: packController.close()
            }
        }
    }
}
