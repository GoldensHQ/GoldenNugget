// Read-only tweak help dialog.
// Context: tweakInfoController (titleText/blocks/closeText), themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    Keys.onEscapePressed: (event) => {
        tweakInfoController.close()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical: AppScrollBar {
                parent: scroll
                x: scroll.width - width
                y: scroll.topPadding
                height: scroll.availableHeight
            }

            ColumnLayout {
                width: scroll.availableWidth - 10
                spacing: 14

                Repeater {
                    model: tweakInfoController.blocks
                    delegate: Text {
                        required property var modelData
                        Layout.fillWidth: true
                        text: modelData.text
                        color: modelData.kind === "muted"
                               ? themePalette.muted : themePalette.text
                        font.pixelSize: modelData.kind === "title" ? 17
                                       : (modelData.kind === "muted" ? 13 : 14)
                        font.weight: modelData.kind === "title"
                                     ? Font.Bold : Font.Normal
                        wrapMode: Text.WordWrap
                        textFormat: Text.PlainText
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 48
            radius: 14
            color: closeHover.containsMouse
                   ? themePalette.surfaceHover : themePalette.card
            border.width: 1
            border.color: themePalette.border

            Text {
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: tweakInfoController.closeText
                color: themePalette.text
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: closeHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: tweakInfoController.close()
            }
        }
    }
}
