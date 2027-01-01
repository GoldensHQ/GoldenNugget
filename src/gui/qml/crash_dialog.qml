// Friendly error report for uncaught exceptions and apply failures.
// crashController comes from src/gui/crash_ui.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        crashController.reject()
        event.accepted = true
    }
    Keys.onReturnPressed: (event) => {
        crashController.accept()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 8

        Text {
            Layout.fillWidth: true
            text: crashController.heading
            color: themePalette.text
            font.pixelSize: 16
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            text: crashController.severity
            color: themePalette.text
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            text: crashController.fault
            color: themePalette.text
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        Text {
            visible: crashController.thread.length > 0
            Layout.fillWidth: true
            text: crashController.thread
            color: themePalette.text
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            text: crashController.friendly
            color: "#007AFF"
            font.pixelSize: 13
            font.italic: true
            wrapMode: Text.WordWrap
        }

        Text {
            visible: crashController.detailed.length > 0
            Layout.fillWidth: true
            text: crashController.detailed
            color: themePalette.text
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        ScrollView {
            id: summaryScroll
            Layout.fillWidth: true
            Layout.preferredHeight: 64
            clip: true
            ScrollBar.horizontal: AppScrollBar {
                parent: summaryScroll
                orientation: Qt.Horizontal
                x: summaryScroll.leftPadding
                y: summaryScroll.height - height
                width: summaryScroll.availableWidth
            }
            ScrollBar.vertical: AppScrollBar {
                parent: summaryScroll
                x: summaryScroll.width - width
                y: summaryScroll.topPadding
                height: summaryScroll.availableHeight
            }

            TextArea {
                id: summaryArea
                readOnly: true
                text: crashController.summary
                color: themePalette.text
                font.pixelSize: 12
                wrapMode: TextArea.WrapAnywhere
                selectByMouse: true
                background: Rectangle {
                    color: themePalette.input
                    border.width: 1
                    border.color: themePalette.border
                    radius: 8
                }
            }
        }

        ScrollView {
            id: detailsScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            ScrollBar.horizontal: AppScrollBar {
                parent: detailsScroll
                orientation: Qt.Horizontal
                x: detailsScroll.leftPadding
                y: detailsScroll.height - height
                width: detailsScroll.availableWidth
            }
            ScrollBar.vertical: AppScrollBar {
                parent: detailsScroll
                x: detailsScroll.width - width
                y: detailsScroll.topPadding
                height: detailsScroll.availableHeight
            }

            TextArea {
                id: detailsArea
                readOnly: true
                text: crashController.traceback
                placeholderText: crashController.detailsPlaceholder
                color: themePalette.text
                placeholderTextColor: themePalette.muted
                font.family: "monospace"
                font.pixelSize: 12
                wrapMode: TextArea.WrapAnywhere
                selectByMouse: true
                background: Rectangle {
                    color: themePalette.input
                    border.width: 1
                    border.color: themePalette.border
                    radius: 8
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: crashController.logText
            color: themePalette.muted
            font.pixelSize: 10
            wrapMode: Text.WrapAnywhere
        }

        Flow {
            Layout.fillWidth: true
            layoutDirection: Qt.RightToLeft
            spacing: 8

            Repeater {
                model: crashController.buttons
                delegate: Rectangle {
                    id: button
                    required property var modelData
                    width: label.implicitWidth + 24
                    height: 38
                    radius: 14
                    color: buttonArea.containsMouse
                           ? (modelData.destructive
                              ? themePalette.error
                              : themePalette.surfaceHover)
                           : (modelData.primary
                              ? themePalette.accent
                              : themePalette.card)
                    border.width: modelData.primary ? 0 : 1
                    border.color: themePalette.border

                    Text {
                        id: label
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: button.modelData.label
                        color: button.modelData.primary
                               ? themePalette.onAccent : themePalette.text
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: buttonArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: crashController.trigger(button.modelData.action)
                    }
                }
            }
        }
    }

    Component.onCompleted: forceActiveFocus()
}
