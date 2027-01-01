// Home feature tiles and the compact catalog / mobile / supervision rows.
// homeController comes from src/gui/ios/home.py; it owns every visible value
// (tile visibility from HotLoad / passcode support / status-bar toggles, the
// catalog badge caption) so the QML only lays them out.

import QtQuick
import QtQuick.Layouts

Item {
    id: root

    // Read by HomeCardsView so the widget in the scroll layout reserves
    // exactly the room the tiles need at the current width.
    property int contentHeight: content.implicitHeight

    component LinkRow: GlassCard {
        id: link
        required property var rowData

        Layout.fillWidth: true
        Layout.preferredHeight: 64
        Layout.minimumHeight: rowData !== undefined ? rowData.minHeight : 0
        interactive: rowData !== undefined && rowData.enabled
        simpleGlass: homeController.simpleGlass
        reduceMotion: homeController.reduceMotion
        visible: rowData !== undefined && rowData.visible
        opacity: rowData !== undefined && rowData.enabled ? 1.0 : 0.55

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 14
            anchors.rightMargin: 14
            spacing: 10

            Text {
                visible: link.rowData !== undefined && link.rowData.chevronLeft
                text: "\u2039"
                color: themePalette.muted
                font.pixelSize: 22
                font.weight: Font.DemiBold
            }

            Image {
                Layout.preferredWidth: 34
                Layout.preferredHeight: 34
                sourceSize.width: 34
                sourceSize.height: 34
                fillMode: Image.PreserveAspectFit
                smooth: true
                source: {
                    if (link.rowData === undefined)
                        return ""
                    return qmlIcons.url(link.rowData.icon, themePalette.text, 34)
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 2

                Text {
                    Layout.fillWidth: true
                    text: link.rowData !== undefined ? link.rowData.title : ""
                    color: themePalette.text
                    font.pixelSize: 17
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }

                Text {
                    Layout.fillWidth: true
                    text: link.rowData !== undefined ? link.rowData.caption : ""
                    color: themePalette.muted
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }
            }

            Text {
                visible: link.rowData !== undefined && !link.rowData.chevronLeft
                text: "\u203A"
                color: themePalette.muted
                font.pixelSize: 22
                font.weight: Font.DemiBold
            }
        }

        MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            enabled: link.rowData !== undefined && link.rowData.enabled
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                if (link.rowData !== undefined)
                    homeController.activateRow(link.rowData.key)
            }
        }
    }

    component FeatureTile: GlassCard {
        id: tile
        required property var tileData

        width: 160
        height: tileColumn.implicitHeight + 36
        insetEdge: true
        interactive: tileData !== undefined && tileData.enabled
        simpleGlass: homeController.simpleGlass
        reduceMotion: homeController.reduceMotion
        visible: tileData !== undefined && tileData.visible
        opacity: tileData !== undefined && tileData.enabled ? 1.0 : 0.55

        ColumnLayout {
            id: tileColumn
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.topMargin: 20
            anchors.leftMargin: 10
            anchors.rightMargin: 10
            spacing: 12

            Item {
                Layout.fillWidth: true
                Layout.preferredHeight: 128

                Image {
                    id: artwork
                    anchors.centerIn: parent
                    anchors.horizontalCenterOffset: tile.tileData !== undefined
                                                    ? tile.tileData.offset : 0
                    width: tile.tileData !== undefined
                           ? Math.min(parent.width, tile.tileData.iconSize) : 100
                    height: width
                    readonly property int pixels: Math.max(1, Math.round(width))
                    sourceSize.width: pixels
                    sourceSize.height: pixels
                    fillMode: Image.PreserveAspectFit
                    smooth: true
                    // Before the first layout the tile has no width; asking
                    // the icon provider for a 1px image only logs failures.
                    source: {
                        if (tile.tileData === undefined || pixels < 8)
                            return ""
                        return qmlIcons.url(tile.tileData.icon, themePalette.text,
                                            pixels)
                    }
                }
            }

            // Fixed two-line title and three-line caption slots keep every
            // tile the same height, so long translated labels never spill
            // past the card and no card sticks out of its row.
            Text {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                text: tile.tileData !== undefined ? tile.tileData.title : ""
                color: tile.tileData !== undefined && tile.tileData.enabled
                       ? themePalette.text : themePalette.disabled
                font.pixelSize: 16
                font.weight: Font.DemiBold
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignBottom
                wrapMode: Text.Wrap
                maximumLineCount: 2
                elide: Text.ElideRight
            }

            Text {
                Layout.fillWidth: true
                Layout.preferredHeight: 51
                text: tile.tileData !== undefined ? tile.tileData.caption : ""
                color: tile.tileData !== undefined && tile.tileData.enabled
                       ? themePalette.muted : themePalette.disabled
                font.pixelSize: 12
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignTop
                wrapMode: Text.Wrap
                maximumLineCount: 3
                elide: Text.ElideRight
            }
        }

        Accessible.role: Accessible.Button
        Accessible.name: tileData !== undefined ? tileData.title : ""
        Accessible.description: tileData !== undefined ? tileData.description : ""

        MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            enabled: tile.tileData !== undefined && tile.tileData.enabled
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                if (tile.tileData !== undefined)
                    homeController.activateTile(tile.tileData.key)
            }
        }
    }

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            LinkRow {
                Layout.fillWidth: true
                Layout.preferredWidth: 0
                rowData: homeController.catalog
            }

            LinkRow {
                Layout.fillWidth: true
                Layout.preferredWidth: 0
                rowData: homeController.mobile
            }
        }

        Item {
            id: tileArea
            Layout.fillWidth: true
            Layout.preferredHeight: tileFlow.implicitHeight

            // Balanced rows like the old _CardGrid: at most 6 columns, and
            // the last row is filled instead of left dangling (7 tiles become
            // 4 + 3, not 6 + 1).
            readonly property int visibleCount: homeController.visibleTiles.length
            readonly property int fit: Math.max(1, Math.min(
                6, Math.floor((width + 12) / (140 + 12))))
            readonly property int rows: visibleCount > 0
                ? Math.ceil(visibleCount / fit) : 1
            readonly property int columns: Math.max(
                1, Math.ceil(visibleCount / rows))
            // Integer widths: an exact fractional fit makes the last tile of
            // a full row wrap to the next line on a rounding error.
            readonly property real tileWidth: Math.max(120, Math.min(
                180, Math.floor((width - (columns - 1) * 12) / columns)))

            Flow {
                id: tileFlow
                anchors.horizontalCenter: parent.horizontalCenter
                width: tileArea.columns * tileArea.tileWidth
                       + (tileArea.columns - 1) * 12
                spacing: 12

                Repeater {
                    model: homeController.visibleTiles
                    // A wrapper: an inline component cannot see the Repeater's
                    // modelData context property, so the wrapper receives it
                    // and hands it to the tile.
                    delegate: Item {
                        id: tileHost
                        width: tileItem.width
                        height: tileItem.height

                        FeatureTile {
                            id: tileItem
                            // Repeater's modelData context property: declaring
                            // a required property with the same name shadows
                            // it and leaves the tile without data.
                            tileData: modelData
                            width: tileArea.tileWidth
                        }
                    }
                }
            }
        }

        LinkRow {
            Layout.fillWidth: true
            rowData: homeController.supervision
        }
    }
}
