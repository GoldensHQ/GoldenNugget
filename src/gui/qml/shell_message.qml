// Generic shell message dialog (info / warning / question / password prompt).
// dialogController comes from src/gui/main_window_mixins.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        dialogController.cancel()
        event.accepted = true
    }
    Keys.onReturnPressed: (event) => {
        dialogController.acceptDefault()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Image {
                visible: dialogController.iconUrl.length > 0
                source: dialogController.iconUrl
                Layout.preferredWidth: 28
                Layout.preferredHeight: 28
                Layout.alignment: Qt.AlignTop
                fillMode: Image.PreserveAspectFit
                sourceSize.width: 28
                sourceSize.height: 28
            }

            Text {
                Layout.fillWidth: true
                text: dialogController.title
                color: themePalette.text
                font.pixelSize: 19
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: themePalette.card
            radius: 14
            border.width: 1
            border.color: themePalette.border

            Flickable {
                id: bodyFlick
                anchors.fill: parent
                anchors.margins: 16
                clip: true
                contentWidth: width
                contentHeight: body.implicitHeight
                boundsBehavior: Flickable.StopAtBounds
                ScrollBar.vertical: AppScrollBar {}

                ColumnLayout {
                    id: body
                    width: bodyFlick.width
                    spacing: 10

                    Text {
                        Layout.fillWidth: true
                        text: dialogController.text
                        color: themePalette.text
                        font.pixelSize: 14
                        wrapMode: Text.WordWrap
                        textFormat: Text.PlainText
                    }

                    Text {
                        visible: dialogController.informative.length > 0
                        Layout.fillWidth: true
                        text: dialogController.informative
                        color: themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                        textFormat: Text.PlainText
                    }

                    Rectangle {
                        visible: dialogController.detail.length > 0
                        Layout.fillWidth: true
                        Layout.preferredHeight: 30
                        radius: 8
                        color: detailHover.containsMouse ? themePalette.surfaceHover
                                                         : "transparent"

                        Text {
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: dialogController.detailOpen ? "Hide Details"
                                                             : "Show Details"
                            color: themePalette.muted
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: detailHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: dialogController.toggleDetail()
                        }
                    }

                    Text {
                        visible: dialogController.detailOpen
                        Layout.fillWidth: true
                        text: dialogController.detail
                        color: themePalette.muted
                        font.pixelSize: 12
                        font.family: "monospace"
                        wrapMode: Text.WrapAnywhere
                        textFormat: Text.PlainText
                    }

                    Text {
                        visible: dialogController.inputVisible
                        Layout.fillWidth: true
                        text: dialogController.inputLabel
                        color: themePalette.muted
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }

                    TextField {
                        id: input
                        visible: dialogController.inputVisible
                        Layout.fillWidth: true
                        Layout.preferredHeight: 42
                        placeholderText: ""
                        echoMode: dialogController.inputPassword
                                  ? TextInput.Password : TextInput.Normal
                        color: themePalette.text
                        font.pixelSize: 14
                        selectByMouse: true
                        background: Rectangle {
                            radius: 10
                            color: themePalette.input
                            border.width: 1
                            border.color: input.activeFocus ? themePalette.accent
                                                            : themePalette.border
                        }
                        Component.onCompleted: forceActiveFocus()
                        onTextChanged: dialogController.setInputText(text)
                    }

                    Item {
                        visible: dialogController.checkVisible
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.max(checkBox.height,
                                                         checkLabel.implicitHeight)

                        RowLayout {
                            anchors.fill: parent
                            spacing: 10

                            Rectangle {
                                id: checkBox
                                Layout.preferredWidth: 18
                                Layout.preferredHeight: 18
                                radius: 5
                                color: dialogController.checkChecked ? themePalette.accent
                                                                     : "transparent"
                                border.width: 1
                                border.color: dialogController.checkChecked
                                              ? themePalette.accent : themePalette.border

                                Text {
                                    anchors.centerIn: parent
                                    visible: dialogController.checkChecked
                                    text: "✓"
                                    color: themePalette.onAccent
                                    font.pixelSize: 12
                                    font.weight: Font.Bold
                                }
                            }

                            Text {
                                id: checkLabel
                                Layout.fillWidth: true
                                text: dialogController.checkText
                                color: themePalette.text
                                font.pixelSize: 13
                                wrapMode: Text.WordWrap
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: dialogController.setChecked(
                                           !dialogController.checkChecked)
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Repeater {
                model: JSON.parse(dialogController.buttonsJson)

                delegate: Rectangle {
                    id: button

                    required property var modelData
                    required property int index

                    Layout.fillWidth: true
                    Layout.preferredHeight: 44
                    radius: 14
                    color: {
                        if (modelData.danger)
                            return buttonHover.containsMouse
                                   ? themePalette.error : themePalette.card
                        return buttonHover.containsMouse
                               ? themePalette.surfaceHover : themePalette.card
                    }
                    border.width: 1
                    border.color: modelData.default ? themePalette.accent
                                                    : themePalette.border

                    Text {
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: button.modelData.label
                        color: button.modelData.danger ? themePalette.error
                                                      : themePalette.text
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                    }

                    MouseArea {
                        id: buttonHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: dialogController.choose(button.index)
                    }
                }
            }
        }
    }
}
