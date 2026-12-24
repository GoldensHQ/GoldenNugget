// Passcode theme downloader content, embedded in the shared bottom card.
// Context: controller, themeModel, themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    function localFileUrl(path) {
        if (!path)
            return ""
        var p = path.replace(/\\/g, "/")
        if (/^[A-Za-z]:\//.test(p))
            return "file:///" + p
        return "file://" + p
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        Text {
            text: controller.statusText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        GridView {
            id: grid
            objectName: "passcodeThemeGrid"
            Layout.fillWidth: true
            Layout.fillHeight: true
            cellWidth: 180 + 12
            cellHeight: 240 + 12
            clip: true
            model: themeModel
            cacheBuffer: 600

            SmoothWheel {
                flickable: grid
            }

            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
            }

            delegate: Rectangle {
                width: 180
                height: 240
                radius: 12
                color: themePalette.chip
                border.width: 1
                border.color: themePalette.border

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: controller.themeClicked(index)
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 4

                    AnimatedImage {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 140
                        fillMode: Image.PreserveAspectFit
                        source: root.localFileUrl(previewPath)
                        playing: visible && !controller.busy
                        Component.onCompleted: controller.requestPreview(index)
                    }

                    Text {
                        text: name
                        color: themePalette.text
                        font.pixelSize: 13
                        font.bold: true
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                    }

                    Text {
                        text: author
                        color: themePalette.muted
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                        maximumLineCount: 1
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                    }

                    Text {
                        text: source
                        color: themePalette.muted
                        font.pixelSize: 10
                        wrapMode: Text.WordWrap
                        maximumLineCount: 1
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                    }
                    Item { Layout.fillHeight: true }
                }
            }
        }
    }
}
