// Read-only selection preview (plain text or a grouped comparison table).
// Context: applyPreviewController, themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        Text {
            Layout.fillWidth: true
            text: applyPreviewController.noteText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: themePalette.input
            radius: 10
            border.width: 1
            border.color: themePalette.border
            clip: true

            // Plain-text mode (no preview data yet / error message).
            ScrollView {
                id: plainScroll
                anchors.fill: parent
                anchors.margins: 12
                visible: !applyPreviewController.treeMode
                clip: true
                contentWidth: availableWidth

                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical: AppScrollBar {
                    parent: plainScroll
                    x: plainScroll.width - width
                    y: plainScroll.topPadding
                    height: plainScroll.availableHeight
                }

                TextArea {
                    width: plainScroll.availableWidth
                    text: applyPreviewController.detailsText
                    readOnly: true
                    selectByMouse: true
                    wrapMode: TextEdit.Wrap
                    textFormat: TextEdit.PlainText
                    color: themePalette.text
                    selectionColor: themePalette.accent
                    selectedTextColor: themePalette.onAccent
                    font.pixelSize: 14
                    background: null
                    padding: 0
                }
            }

            // Comparison table mode.
            ColumnLayout {
                anchors.fill: parent
                visible: applyPreviewController.treeMode
                spacing: 0

                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 40
                    color: themePalette.chip

                    Row {
                        anchors.fill: parent
                        anchors.leftMargin: 12
                        anchors.rightMargin: 12

                        Text {
                            width: parent.width * 0.42
                            anchors.verticalCenter: parent.verticalCenter
                            text: applyPreviewController.settingLabel
                            color: themePalette.muted
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        Text {
                            width: parent.width * 0.27
                            anchors.verticalCenter: parent.verticalCenter
                            text: applyPreviewController.beforeLabel
                            color: themePalette.muted
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        Text {
                            width: parent.width - parent.width * 0.69
                            anchors.verticalCenter: parent.verticalCenter
                            text: applyPreviewController.afterLabel
                            color: themePalette.muted
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                    }
                }

                ListView {
                    id: rowsList
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    clip: true
                    model: applyPreviewController.rows
                    boundsBehavior: Flickable.StopAtBounds
                    cacheBuffer: 400

                    ScrollBar.vertical: AppScrollBar {}

                    SmoothWheel {
                        flickable: rowsList
                    }

                    delegate: Item {
                        id: rowDelegate
                        required property var modelData
                        width: rowsList.width
                        height: modelData.group
                                ? groupText.implicitHeight + 22
                                : Math.max(30, Math.max(settingText.implicitHeight,
                                                        beforeText.implicitHeight,
                                                        afterText.implicitHeight) + 16)

                        Rectangle {
                            visible: rowDelegate.modelData.group
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            height: 1
                            color: themePalette.divider
                        }

                        Text {
                            id: groupText
                            visible: rowDelegate.modelData.group
                            x: 12
                            width: parent.width - 24
                            anchors.verticalCenter: parent.verticalCenter
                            text: rowDelegate.modelData.title
                            color: themePalette.text
                            font.pixelSize: 13
                            font.weight: Font.Bold
                            wrapMode: Text.WordWrap
                            textFormat: Text.PlainText
                        }

                        Text {
                            id: settingText
                            visible: !rowDelegate.modelData.group
                            x: 12
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width * 0.42 - 20
                            text: rowDelegate.modelData.title
                            color: themePalette.text
                            font.pixelSize: 14
                            wrapMode: Text.WordWrap
                            textFormat: Text.PlainText
                        }
                        Text {
                            id: beforeText
                            visible: !rowDelegate.modelData.group
                            x: parent.width * 0.42 + 4
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width * 0.27 - 12
                            text: rowDelegate.modelData.before
                            color: themePalette.muted
                            font.pixelSize: 14
                            wrapMode: Text.WordWrap
                            textFormat: Text.PlainText
                        }
                        Text {
                            id: afterText
                            visible: !rowDelegate.modelData.group
                            x: parent.width * 0.69 + 4
                            anchors.verticalCenter: parent.verticalCenter
                            width: parent.width * 0.31 - 16
                            text: rowDelegate.modelData.after
                            color: themePalette.text
                            font.pixelSize: 14
                            wrapMode: Text.WordWrap
                            textFormat: Text.PlainText
                        }
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 48
            radius: 14
            color: backHover.containsMouse
                   ? themePalette.surfaceHover : themePalette.card
            border.width: 1
            border.color: themePalette.border
            activeFocusOnTab: true

            Text {
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: applyPreviewController.backText
                color: themePalette.text
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: backHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: applyPreviewController.close()
            }
        }
    }
}
