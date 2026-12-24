// Import a GoldenNugget share code or QR image.
// Context properties set by src/gui/dialogs/share_preset.py:
//   themePalette, importController (statusText/statusVisible/hasData/nameText/
//   riskTitle/riskColor/riskFactors), headingText, hintText, codePlaceholder,
//   codeAccessible, pasteText, openImageText, namePlaceholder, cancelText,
//   previewText, importText.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    Connections {
        target: importController
        function onCodeRequested(text) {
            codeArea.text = text
        }
        function onNameRequested(text) {
            nameField.text = text
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: headingText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
        }

        Text {
            Layout.fillWidth: true
            text: hintText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        TextArea {
            id: codeArea
            Layout.fillWidth: true
            Layout.preferredHeight: 84
            placeholderText: codePlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 13
            wrapMode: TextArea.Wrap
            selectByMouse: true
            Accessible.name: codeAccessible
            onTextChanged: importController.codeEdited(text)
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: themePalette.border
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                Layout.preferredWidth: pasteLabel.implicitWidth + 32
                Layout.preferredHeight: 42
                originalRadius: 12
                color: pasteHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: pasteLabel
                    anchors.centerIn: parent
                    text: pasteText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: pasteHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: importController.paste()
                }
            }

            ActionSurface {
                Layout.preferredWidth: openLabel.implicitWidth + 32
                Layout.preferredHeight: 42
                originalRadius: 12
                color: openHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: openLabel
                    anchors.centerIn: parent
                    text: openImageText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: openHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: importController.openImage()
                }
            }

            Item { Layout.fillWidth: true }
        }

        Text {
            Layout.fillWidth: true
            visible: importController.statusVisible
            text: importController.statusText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        // ----- risk verdict -----
        Rectangle {
            visible: importController.hasData
            Layout.fillWidth: true
            implicitHeight: riskBody.implicitHeight + 20
            radius: themePalette.original ? 10 : themePalette.metrics.small
            color: themePalette.card
            border.width: 1
            border.color: themePalette.border

            Rectangle {
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: 4
                radius: 2
                color: importController.riskColor
            }

            ColumnLayout {
                id: riskBody
                anchors.fill: parent
                anchors.leftMargin: 18
                anchors.rightMargin: 14
                anchors.topMargin: 10
                anchors.bottomMargin: 10
                spacing: 4

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        text: "●"
                        color: importController.riskColor
                        font.pixelSize: 15
                    }
                    Text {
                        Layout.fillWidth: true
                        text: importController.riskTitle
                        color: themePalette.text
                        font.pixelSize: 15
                        font.weight: Font.Bold
                        wrapMode: Text.WordWrap
                    }
                }

                Repeater {
                    model: importController.riskFactors
                    delegate: Text {
                        required property string modelData
                        Layout.fillWidth: true
                        text: modelData
                        color: themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                        textFormat: Text.PlainText
                    }
                }
            }
        }

        TextField {
            id: nameField
            Layout.fillWidth: true
            visible: importController.hasData
            text: importController.nameText
            placeholderText: namePlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            onTextChanged: importController.nameEdited(text)
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: themePalette.border
            }
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                color: cancelHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: cancelText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: importController.cancel()
                }
            }

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                enabled: importController.hasData
                opacity: enabled ? 1.0 : 0.5
                color: previewHover.containsMouse && enabled
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: previewText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: previewHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: importController.preview()
                }
            }

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                enabled: importController.hasData
                opacity: enabled ? 1.0 : 0.5
                color: importHover.containsMouse && enabled
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    anchors.centerIn: parent
                    text: importText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: importHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: importController.importCode()
                }
            }
        }
    }
}
