// Text / integer entry dialog for the Status Bar rows.
// Context: valueController (titleText / valueText / placeholder / hintText /
// okEnabled / confirmText / cancelText), themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        valueController.cancel()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        Text {
            Layout.fillWidth: true
            text: valueController.titleText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        TextField {
            id: input
            Layout.fillWidth: true
            text: valueController.valueText
            placeholderText: valueController.placeholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 16
            selectByMouse: true
            onTextEdited: valueController.setValue(text)
            onAccepted: valueController.accept()
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: input.activeFocus
                              ? themePalette.accent : themePalette.border
            }
            Component.onCompleted: {
                forceActiveFocus()
                selectAll()
            }
        }

        Text {
            visible: valueController.hintText.length > 0
            Layout.fillWidth: true
            text: valueController.hintText
            color: themePalette.muted
            font.pixelSize: 12
            wrapMode: Text.WordWrap
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                originalRadius: 12
                color: cancelHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: valueController.cancelText
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: valueController.cancel()
                }
            }

            ActionSurface {
                id: okButton
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                originalRadius: 12
                enabled: valueController.okEnabled
                opacity: enabled ? 1.0 : 0.45
                color: !enabled
                       ? themePalette.chip
                       : (okHover.containsMouse
                          ? themePalette.accentHover : themePalette.accent)

                Text {
                    anchors.centerIn: parent
                    text: valueController.confirmText
                    color: okButton.enabled
                           ? themePalette.onAccent : themePalette.muted
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: okHover
                    anchors.fill: parent
                    enabled: okButton.enabled
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: valueController.accept()
                }
            }
        }
    }
}
