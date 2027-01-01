// Reset PosterBoard dialog: pick what a reset clears.
// Context properties set by src/gui/ios/posterboard.py (_ResetDialog):
//   themePalette, texts, dialogController (checkbox state + accept/cancel).

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    component CheckRow: Item {
        id: checkRow
        property string label
        property bool checked
        signal toggled(bool checked)

        Layout.fillWidth: true
        implicitWidth: checkRowRow.implicitWidth
        implicitHeight: checkRowRow.implicitHeight

        // The controls live in a Row; the click surface is an overlay on the
        // Item instead of a Row child (anchors.fill is illegal inside Row).
        Row {
            id: checkRowRow
            width: parent.width
            spacing: 10

            Rectangle {
                width: 22
                height: 22
                radius: 6
                anchors.verticalCenter: parent.verticalCenter
                color: checkRow.checked ? themePalette.accent : themePalette.chip
                border.width: 1
                border.color: checkRow.checked ? themePalette.accent : themePalette.border

                Text {
                    anchors.centerIn: parent
                    visible: checkRow.checked
                    text: "\u2713"
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                width: checkRow.width - 32
                text: checkRow.label
                color: themePalette.text
                font.pixelSize: 14
                wrapMode: Text.WordWrap
            }
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: checkRow.toggled(!checkRow.checked)
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        Text {
            text: texts.title
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
            Layout.fillWidth: true
        }
        Text {
            text: texts.description
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        CheckRow {
            label: texts.full
            checked: dialogController.full
            onToggled: (checked) => dialogController.setFull(checked)
        }
        CheckRow {
            label: texts.collections
            checked: dialogController.collections
            onToggled: (checked) => dialogController.setCollections(checked)
        }
        CheckRow {
            label: texts.suggested
            checked: dialogController.suggested
            onToggled: (checked) => dialogController.setSuggested(checked)
        }
        CheckRow {
            label: texts.gallery
            checked: dialogController.gallery
            onToggled: (checked) => dialogController.setGallery(checked)
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Item { Layout.fillWidth: true }

            Rectangle {
                width: cancelLabel.implicitWidth + 32
                height: 40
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
                    text: texts.cancel
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.cancel()
                }
            }

            Rectangle {
                width: resetLabel.implicitWidth + 32
                height: 40
                radius: 12
                color: resetHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: resetLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: texts.reset
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: resetHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.accept()
                }
            }
        }
    }
}
