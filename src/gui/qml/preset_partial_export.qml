// Partial preset export picker.
// Context properties set by src/gui/dialogs/preset_partial_export.py:
//   themePalette, exportModel (rowKind/rowLabel/rowChecked/rowGroup/rowTweak),
//   exportController, hintText, exportText, cancelText.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: hintText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        ListView {
            id: list
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            model: exportModel
            spacing: 2
            boundsBehavior: Flickable.StopAtBounds

            ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }

            delegate: Item {
                id: rowItem
                required property int rowKind
                required property string rowLabel
                required property bool rowChecked
                required property int rowGroup
                required property int rowTweak

                width: list.width
                height: rowKind === 0 ? 34 : 32

                // ----- group header -----
                Text {
                    visible: rowItem.rowKind === 0
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.right: parent.right
                    text: rowItem.rowLabel
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }

                // ----- checkbox row -----
                Rectangle {
                    visible: rowItem.rowKind !== 0
                    anchors.fill: parent
                    anchors.leftMargin: rowItem.rowKind === 2 ? 18 : 0
                    radius: themePalette.metrics.small
                    color: rowHover.containsMouse
                           ? themePalette.surfaceHover : "transparent"

                    Row {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left
                        anchors.leftMargin: 6
                        spacing: 10

                        Rectangle {
                            width: 18
                            height: 18
                            radius: 4
                            anchors.verticalCenter: parent.verticalCenter
                            color: rowItem.rowChecked
                                   ? themePalette.accent : themePalette.input
                            border.width: 1
                            border.color: rowItem.rowChecked
                                         ? themePalette.accent : themePalette.border

                            Text {
                                anchors.centerIn: parent
                                visible: rowItem.rowChecked
                                text: "✓"
                                color: themePalette.onAccent
                                font.pixelSize: 12
                                font.weight: Font.Bold
                            }
                        }

                        Text {
                            anchors.verticalCenter: parent.verticalCenter
                            text: rowItem.rowLabel
                            color: themePalette.text
                            font.pixelSize: 13
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        id: rowHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if (rowItem.rowKind === 1) {
                                exportController.setGroup(rowItem.rowGroup, !rowItem.rowChecked)
                            } else {
                                exportController.setTweak(
                                    rowItem.rowGroup, rowItem.rowTweak, !rowItem.rowChecked)
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Item { Layout.fillWidth: true }

            ActionSurface {
                Layout.preferredWidth: cancelLabel.implicitWidth + 32
                Layout.preferredHeight: 42
                originalRadius: 12
                color: cancelHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: cancelLabel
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
                    onClicked: exportController.cancel()
                }
            }

            ActionSurface {
                Layout.preferredWidth: exportLabel.implicitWidth + 32
                Layout.preferredHeight: 42
                originalRadius: 12
                color: exportHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: exportLabel
                    anchors.centerIn: parent
                    text: exportText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: exportHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: exportController.accept()
                }
            }
        }
    }
}
