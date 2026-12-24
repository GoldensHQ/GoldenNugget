// RGBA colour picker.
// Context: dialogController (red/green/blue/alpha/hex/preview), headingText,
// hexLabel, redLabel, greenLabel, blueLabel, alphaLabel, cancelText,
// confirmText, themePalette.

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

    component ChannelSlider: RowLayout {
        id: channel
        property string label
        property int channelValue
        signal moved(int value)

        Layout.fillWidth: true
        spacing: 10

        Text {
            text: channel.label
            color: themePalette.muted
            font.pixelSize: 13
            Layout.preferredWidth: 52
        }
        Slider {
            Layout.fillWidth: true
            from: 0
            to: 255
            stepSize: 1
            value: channel.channelValue
            onMoved: channel.moved(Math.round(value))
        }
        Text {
            text: Math.round(channel.channelValue)
            color: themePalette.text
            font.pixelSize: 13
            Layout.preferredWidth: 32
            horizontalAlignment: Text.AlignRight
        }
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 10

        Text {
            Layout.fillWidth: true
            text: headingText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 14

            Rectangle {
                objectName: "colorPreview"
                Layout.preferredWidth: 56
                Layout.preferredHeight: 56
                radius: 12
                color: dialogController.preview
                border.width: 1
                border.color: themePalette.border
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6

                Text {
                    text: hexLabel
                    color: themePalette.muted
                    font.pixelSize: 12
                }
                TextField {
                    id: hexField
                    Layout.fillWidth: true
                    text: dialogController.hex
                    color: themePalette.text
                    font.pixelSize: 13
                    selectByMouse: true
                    onEditingFinished: dialogController.setHex(text)
                    background: Rectangle {
                        color: themePalette.input
                        radius: themePalette.metrics.small
                        border.width: 1
                        border.color: themePalette.border
                    }
                }
            }
        }

        ChannelSlider {
            label: redLabel
            channelValue: dialogController.red
            onMoved: (value) => dialogController.setRed(value)
        }
        ChannelSlider {
            label: greenLabel
            channelValue: dialogController.green
            onMoved: (value) => dialogController.setGreen(value)
        }
        ChannelSlider {
            label: blueLabel
            channelValue: dialogController.blue
            onMoved: (value) => dialogController.setBlue(value)
        }
        ChannelSlider {
            label: alphaLabel
            channelValue: dialogController.alpha
            onMoved: (value) => dialogController.setAlpha(value)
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
                    onClicked: dialogController.cancel()
                }
            }

            ActionSurface {
                Layout.fillWidth: true
                Layout.preferredHeight: 44
                originalRadius: 12
                color: confirmHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    anchors.centerIn: parent
                    text: confirmText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: confirmHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.accept()
                }
            }
        }
    }
}
