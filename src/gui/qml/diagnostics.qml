// Export Diagnostics dialog: editable report JSON before saving.
// Context: diagnosticsController, themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    Keys.onEscapePressed: (event) => {
        diagnosticsController.close()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        Text {
            Layout.fillWidth: true
            text: diagnosticsController.descriptionText
            color: themePalette.text
            font.pixelSize: 14
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: themePalette.input
            radius: themePalette.original ? 10 : themePalette.metrics.small
            border.width: 1
            border.color: themePalette.border
            clip: true

            ScrollView {
                id: scroll
                anchors.fill: parent
                anchors.margins: 12
                clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AsNeeded
                ScrollBar.vertical.policy: ScrollBar.AsNeeded

                TextArea {
                    id: previewArea
                    width: scroll.availableWidth
                    readOnly: false
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
                    color: themePalette.text
                    selectionColor: themePalette.accent
                    selectedTextColor: themePalette.onAccent
                    font.pixelSize: 14
                    background: null
                    padding: 0
                    onTextChanged: diagnosticsController.setPreviewText(text)
                    Component.onCompleted: text = diagnosticsController.previewText

                    Connections {
                        target: diagnosticsController
                        function onChanged() {
                            if (previewArea.text !== diagnosticsController.previewText)
                                previewArea.text = diagnosticsController.previewText
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                width: saveLabel.implicitWidth + 32
                height: 42
                originalRadius: 12
                color: saveHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: saveLabel
                    anchors.centerIn: parent
                    text: diagnosticsController.saveText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: saveHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: diagnosticsController.save()
                }
            }

            Item { Layout.fillWidth: true }

            ActionSurface {
                width: closeLabel.implicitWidth + 32
                height: 42
                originalRadius: 12
                color: closeHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: closeLabel
                    anchors.centerIn: parent
                    text: diagnosticsController.closeText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: closeHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: diagnosticsController.close()
                }
            }
        }
    }
}
