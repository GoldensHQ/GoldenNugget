// Submit a saved preset to the community catalog.
// Context properties set by src/gui/dialogs/preset_catalog.py:
//   themePalette, submitController, texts, limits.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        submitController.cancel()
        event.accepted = true
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: content.implicitHeight + 48
        boundsBehavior: Flickable.StopAtBounds
        clip: true

        ScrollBar.vertical: AppScrollBar {
            anchors.right: parent.right
            anchors.rightMargin: 4
        }

        SmoothWheel {
            flickable: flick
        }

        ColumnLayout {
            id: content
            x: 24
            y: 20
            width: flick.width - 48
            spacing: 12

            Text {
                Layout.fillWidth: true
                text: texts.heading
                color: themePalette.text
                font.pixelSize: 20
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }

            Text {
                Layout.fillWidth: true
                text: texts.intro
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        text: texts.name
                        color: themePalette.muted
                        font.pixelSize: 12
                    }
                    TextField {
                        id: nameField
                        Layout.fillWidth: true
                        text: submitController.nameText
                        maximumLength: limits.name
                        color: themePalette.text
                        placeholderTextColor: themePalette.muted
                        font.pixelSize: 13
                        selectByMouse: true
                        Accessible.name: texts.name
                        onTextEdited: submitController.setName(text)
                        background: Rectangle {
                            color: themePalette.input
                            radius: 10
                            border.width: 1
                            border.color: nameField.activeFocus
                                          ? themePalette.accent : themePalette.border
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        text: texts.author
                        color: themePalette.muted
                        font.pixelSize: 12
                    }
                    TextField {
                        id: authorField
                        Layout.fillWidth: true
                        text: submitController.authorText
                        maximumLength: limits.author
                        placeholderText: texts.authorPlaceholder
                        color: themePalette.text
                        placeholderTextColor: themePalette.muted
                        font.pixelSize: 13
                        selectByMouse: true
                        Accessible.name: texts.author
                        onTextEdited: submitController.setAuthor(text)
                        background: Rectangle {
                            color: themePalette.input
                            radius: 10
                            border.width: 1
                            border.color: authorField.activeFocus
                                          ? themePalette.accent : themePalette.border
                        }
                    }
                }
            }

            Text {
                text: texts.description
                color: themePalette.muted
                font.pixelSize: 12
            }
            TextArea {
                id: descriptionArea
                Layout.fillWidth: true
                Layout.preferredHeight: 76
                text: submitController.descriptionText
                placeholderText: texts.descriptionPlaceholder
                placeholderTextColor: themePalette.muted
                color: themePalette.text
                font.pixelSize: 13
                wrapMode: TextArea.Wrap
                selectByMouse: true
                Accessible.name: texts.description
                onTextChanged: submitController.setDescription(text)
                background: Rectangle {
                    color: themePalette.input
                    radius: 10
                    border.width: 1
                    border.color: descriptionArea.activeFocus
                                  ? themePalette.accent : themePalette.border
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                ColumnLayout {
                    Layout.fillWidth: true
                    Layout.preferredWidth: 2
                    spacing: 4

                    Text {
                        text: texts.tags
                        color: themePalette.muted
                        font.pixelSize: 12
                    }
                    TextField {
                        id: tagsField
                        Layout.fillWidth: true
                        placeholderText: texts.tagsPlaceholder
                        color: themePalette.text
                        placeholderTextColor: themePalette.muted
                        font.pixelSize: 13
                        selectByMouse: true
                        Accessible.name: texts.tags
                        onTextEdited: submitController.setTags(text)
                        background: Rectangle {
                            color: themePalette.input
                            radius: 10
                            border.width: 1
                            border.color: tagsField.activeFocus
                                          ? themePalette.accent : themePalette.border
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        text: texts.iosMin
                        color: themePalette.muted
                        font.pixelSize: 12
                    }
                    TextField {
                        id: iosMinField
                        Layout.fillWidth: true
                        text: submitController.iosMinText
                        placeholderText: texts.iosAny
                        maximumLength: 8
                        color: themePalette.text
                        placeholderTextColor: themePalette.muted
                        font.pixelSize: 13
                        selectByMouse: true
                        Accessible.name: texts.iosMin
                        onTextEdited: submitController.setIosMin(text)
                        background: Rectangle {
                            color: themePalette.input
                            radius: 10
                            border.width: 1
                            border.color: iosMinField.activeFocus
                                          ? themePalette.accent : themePalette.border
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        text: texts.iosMax
                        color: themePalette.muted
                        font.pixelSize: 12
                    }
                    TextField {
                        id: iosMaxField
                        Layout.fillWidth: true
                        placeholderText: texts.iosAny
                        maximumLength: 8
                        color: themePalette.text
                        placeholderTextColor: themePalette.muted
                        font.pixelSize: 13
                        selectByMouse: true
                        Accessible.name: texts.iosMax
                        onTextEdited: submitController.setIosMax(text)
                        background: Rectangle {
                            color: themePalette.input
                            radius: 10
                            border.width: 1
                            border.color: iosMaxField.activeFocus
                                          ? themePalette.accent : themePalette.border
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                CheckBox {
                    id: testedCheck
                    text: texts.tested
                    font.pixelSize: 13
                    palette.windowText: themePalette.text
                    onToggled: submitController.setTested(checked)
                }
                Text {
                    Layout.fillWidth: true
                    text: texts.testedHint
                    color: themePalette.muted
                    font.pixelSize: 11
                    wrapMode: Text.WordWrap
                }
            }

            // ----- risk verdict -----
            Rectangle {
                Layout.fillWidth: true
                implicitHeight: riskBody.implicitHeight + 20
                radius: 10
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Rectangle {
                    anchors.left: parent.left
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: 4
                    radius: 2
                    color: submitController.riskColor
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
                            color: submitController.riskColor
                            font.pixelSize: 15
                        }
                        Text {
                            Layout.fillWidth: true
                            text: submitController.riskTitle
                            color: themePalette.text
                            font.pixelSize: 15
                            font.weight: Font.Bold
                            wrapMode: Text.WordWrap
                        }
                    }

                    Repeater {
                        model: submitController.riskFactors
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

            Text {
                Layout.fillWidth: true
                visible: submitController.errorVisible
                text: submitController.errorText
                color: themePalette.error
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 12

                Item { Layout.fillWidth: true }

                Rectangle {
                    Layout.preferredWidth: cancelLabel.implicitWidth + 40
                    Layout.preferredHeight: 44
                    radius: 14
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
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: cancelHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: submitController.cancel()
                    }
                }

                Rectangle {
                    Layout.preferredWidth: submitLabel.implicitWidth + 40
                    Layout.preferredHeight: 44
                    radius: 14
                    color: submitHover.containsMouse
                           ? themePalette.accentHover : themePalette.accent

                    Text {
                        id: submitLabel
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: texts.openGithub
                        color: themePalette.onAccent
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: submitHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: submitController.submit()
                    }
                }
            }
        }
    }

    Component.onCompleted: forceActiveFocus()
}
