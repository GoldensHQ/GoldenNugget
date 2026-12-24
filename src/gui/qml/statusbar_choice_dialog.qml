// Searchable single-choice dialog (network labels).
// Context: choiceController (titleText / placeholder / rows / confirmText /
// cancelText), themePalette. Each row: { label, value, selected }.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        choiceController.cancel()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: choiceController.titleText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        TextField {
            id: searchField
            Layout.fillWidth: true
            placeholderText: choiceController.placeholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            selectByMouse: true
            onTextChanged: choiceController.setQuery(text)
            onAccepted: choiceController.accept()
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: searchField.activeFocus
                              ? themePalette.accent : themePalette.border
            }
            Component.onCompleted: forceActiveFocus()
        }

        ListView {
            id: options
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            spacing: 2
            model: choiceController.rows
            boundsBehavior: Flickable.StopAtBounds

            delegate: ActionSurface {
                id: optionRow
                required property var modelData

                width: options.width
                height: 38
                originalRadius: 8
                color: modelData.selected
                       ? themePalette.chip
                       : (optionHover.containsMouse
                          ? themePalette.surfaceHover : "transparent")

                Text {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 10
                    anchors.rightMargin: 10
                    text: optionRow.modelData.label
                    color: optionRow.modelData.selected
                           ? themePalette.accent : themePalette.text
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }

                MouseArea {
                    id: optionHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: choiceController.choose(index)
                }
            }
        }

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
                    text: choiceController.cancelText
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: choiceController.cancel()
                }
            }

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                originalRadius: 12
                color: chooseHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    anchors.centerIn: parent
                    text: choiceController.confirmText
                    color: themePalette.onAccent
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: chooseHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: choiceController.accept()
                }
            }
        }
    }
}
