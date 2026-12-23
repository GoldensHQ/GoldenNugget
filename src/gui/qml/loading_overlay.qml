// Startup loading phase drawn over the main window.
// loadingController comes from src/gui/loading_screen.py.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    radius: 20

    Rectangle {
        id: card
        anchors.centerIn: parent
        width: Math.min(460, root.width)
        height: Math.min(300, root.height)
        radius: 20
        color: themePalette.card
        border.width: 1
        border.color: themePalette.border

        ColumnLayout {
            anchors.fill: parent
            anchors.leftMargin: 24
            anchors.rightMargin: 24
            anchors.topMargin: 46
            anchors.bottomMargin: 46
            spacing: 6

            Image {
                visible: loadingController.iconSource.length > 0
                Layout.alignment: Qt.AlignHCenter
                source: loadingController.iconSource
                sourceSize.width: 64
                sourceSize.height: 64
                Layout.preferredWidth: 64
                Layout.preferredHeight: 64
                fillMode: Image.PreserveAspectFit
            }

            Text {
                Layout.alignment: Qt.AlignHCenter
                text: "GoldenNugget"
                color: themePalette.text
                font.pixelSize: 19
                font.weight: Font.DemiBold
            }

            Text {
                visible: loadingController.stage.length > 0
                Layout.fillWidth: true
                Layout.alignment: Qt.AlignHCenter
                horizontalAlignment: Text.AlignHCenter
                text: loadingController.stage
                color: themePalette.muted
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }

            Item { Layout.fillHeight: true }

            Rectangle {
                id: track
                Layout.fillWidth: true
                Layout.preferredHeight: 4
                Layout.leftMargin: card.width * 0.22 - 24
                Layout.rightMargin: card.width * 0.22 - 24
                radius: 2
                color: themePalette.border

                Rectangle {
                    id: pill
                    width: track.width * 0.34
                    height: track.height
                    radius: 2
                    color: themePalette.accent
                    x: {
                        const p = 1.0 - Math.abs(2.0 * loadingController.phase - 1.0)
                        const eased = p * p * (3.0 - 2.0 * p)
                        return (track.width - width) * eased
                    }
                }
            }
        }
    }
}
