// PosterBoard database fetch wizard (Notice -> Backing Up -> Complete).
// Context properties set by src/gui/dialogs/pb_dialog.py:
//   themePalette, pbController (step/stepTitle/stepMessage/infoText/progress/
//   progressVisible/nextVisible/nextEnabled/cancelVisible/nextText), headingText.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        Text {
            Layout.fillWidth: true
            text: headingText
            color: themePalette.text
            font.pixelSize: 20
            font.weight: Font.DemiBold
        }

        // ----- step indicator -----
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Repeater {
                model: 3
                delegate: Rectangle {
                    required property int index
                    Layout.fillWidth: true
                    implicitHeight: 4
                    radius: 2
                    color: index <= pbController.step
                           ? themePalette.accent : themePalette.chip
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: pbController.stepTitle
            color: themePalette.text
            font.pixelSize: 16
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        // ----- notice / complete message -----
        Text {
            Layout.fillWidth: true
            visible: pbController.stepMessage.length > 0
            text: pbController.stepMessage
            color: themePalette.muted
            font.pixelSize: 14
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        // ----- progress page -----
        ColumnLayout {
            Layout.fillWidth: true
            visible: pbController.progressVisible
            spacing: 12

            Text {
                Layout.fillWidth: true
                text: pbController.infoText
                color: themePalette.text
                font.pixelSize: 14
                wrapMode: Text.WordWrap
                textFormat: Text.PlainText
            }

            ProgressBar {
                Layout.fillWidth: true
                implicitHeight: 12
                from: 0
                to: 100
                value: pbController.progress

                background: Rectangle {
                    implicitHeight: 12
                    radius: 6
                    color: themePalette.chip
                }
                contentItem: Item {
                    Rectangle {
                        width: parent.width * Math.max(0, Math.min(1,
                            pbController.progress / 100))
                        height: parent.height
                        radius: 6
                        color: themePalette.accent
                    }
                }
            }
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Item { Layout.fillWidth: true }

            Rectangle {
                visible: pbController.cancelVisible
                Layout.preferredWidth: cancelLabel.implicitWidth + 32
                Layout.preferredHeight: 42
                radius: 12
                color: cancelHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: cancelLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: qsTr("Cancel")
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: pbController.cancel()
                }
            }

            Rectangle {
                visible: pbController.nextVisible
                enabled: pbController.nextEnabled
                opacity: enabled ? 1.0 : 0.5
                Layout.preferredWidth: nextLabel.implicitWidth + 36
                Layout.preferredHeight: 42
                radius: 12
                color: nextHover.containsMouse && enabled
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: nextLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: pbController.nextText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: nextHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: pbController.next()
                }
            }
        }
    }
}
