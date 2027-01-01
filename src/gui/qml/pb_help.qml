// PosterBoard help dialog.
// Context: pbHelpController (titleText/messageText/okText), themePalette.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    Keys.onEscapePressed: (event) => {
        pbHelpController.reject()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        Text {
            Layout.fillWidth: true
            text: pbHelpController.messageText
            color: themePalette.text
            font.pixelSize: 15
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.alignment: Qt.AlignHCenter
            spacing: 16

            Image {
                Layout.preferredWidth: 138
                Layout.preferredHeight: 300
                Layout.alignment: Qt.AlignVCenter
                source: "qrc:/gui/pb_tutorial1.png"
                sourceSize.width: 138
                sourceSize.height: 300
                fillMode: Image.PreserveAspectFit
                smooth: true
            }
            Image {
                Layout.preferredWidth: 138
                Layout.preferredHeight: 300
                Layout.alignment: Qt.AlignVCenter
                source: "qrc:/gui/pb_tutorial2.png"
                sourceSize.width: 138
                sourceSize.height: 300
                fillMode: Image.PreserveAspectFit
                smooth: true
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            Rectangle {
                width: okLabel.implicitWidth + 36
                height: 42
                radius: 12
                color: okHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: okLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: pbHelpController.okText
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: okHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: pbHelpController.accept()
                }
            }
        }
    }
}
