// Partial preset export picker.
// Context properties set by src/gui/dialogs/preset_partial_export.py:
//   themePalette, exportModel (rowKind/rowLabel/rowChecked/rowPartial/
//   rowGroup/rowTweak/rowExpanded/rowCountText), exportController, texts.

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

        TextField {
            id: searchField
            Layout.fillWidth: true
            Layout.preferredHeight: 38
            placeholderText: searchPlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            selectByMouse: true
            onTextEdited: exportController.setSearch(text)
            background: Rectangle {
                color: themePalette.input
                radius: 10
                border.width: 1
                border.color: searchField.activeFocus
                              ? themePalette.accent : themePalette.border
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                Layout.preferredHeight: 30
                Layout.preferredWidth: allLabel.implicitWidth + 24
                radius: 8
                opacity: exportController.allSelected ? 0.5 : 1.0
                color: allHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.chip
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: allLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: selectAllText
                    color: themePalette.text
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: allHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    enabled: !exportController.allSelected
                    onClicked: exportController.selectAll()
                }
            }

            Rectangle {
                Layout.preferredHeight: 30
                Layout.preferredWidth: clearLabel.implicitWidth + 24
                radius: 8
                opacity: exportController.noneSelected ? 0.5 : 1.0
                color: clearHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.chip
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: clearLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: clearText
                    color: themePalette.text
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: clearHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    enabled: !exportController.noneSelected
                    onClicked: exportController.selectNone()
                }
            }

            Item { Layout.fillWidth: true }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 12
            color: themePalette.card
            border.width: 1
            border.color: themePalette.border
            clip: true

            ListView {
                id: list
                anchors.fill: parent
                anchors.margins: 6
                clip: true
                model: exportModel
                spacing: 2
                boundsBehavior: Flickable.StopAtBounds

                ScrollBar.vertical: AppScrollBar {}

                delegate: Item {
                    id: rowItem
                    required property int rowKind
                    required property string rowLabel
                    required property bool rowChecked
                    required property bool rowPartial
                    required property int rowGroup
                    required property int rowTweak
                    required property bool rowExpanded
                    required property string rowCountText

                    width: list.width
                    height: rowKind === 0 ? 42 : 34

                    // ----- group header -----
                    Rectangle {
                        visible: rowItem.rowKind === 0
                        anchors.fill: parent
                        radius: 10
                        color: groupMouse.containsMouse
                               ? themePalette.surfaceHover : themePalette.chip

                        MouseArea {
                            id: groupMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: exportController.toggleExpanded(rowItem.rowGroup)
                        }

                        RowLayout {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: 10
                            anchors.rightMargin: 12
                            spacing: 10

                            Rectangle {
                                Layout.preferredWidth: 20
                                Layout.preferredHeight: 20
                                radius: 5
                                color: rowItem.rowChecked
                                       ? themePalette.accent : themePalette.input
                                border.width: 1
                                border.color: rowItem.rowChecked || rowItem.rowPartial
                                             ? themePalette.accent : themePalette.border

                                Rectangle {
                                    visible: rowItem.rowPartial && !rowItem.rowChecked
                                    anchors.centerIn: parent
                                    width: 10
                                    height: 2
                                    radius: 1
                                    color: themePalette.accent
                                }
                                Text {
                                    anchors.centerIn: parent
                                    visible: rowItem.rowChecked
                                    text: "✓"
                                    color: themePalette.onAccent
                                    font.pixelSize: 12
                                    font.weight: Font.Bold
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: exportController.toggleGroup(
                                        rowItem.rowGroup, !rowItem.rowChecked)
                                }
                            }

                            Text {
                                text: rowItem.rowExpanded ? "▾" : "▸"
                                color: themePalette.muted
                                font.pixelSize: 13
                            }

                            Text {
                                Layout.fillWidth: true
                                text: rowItem.rowLabel
                                color: themePalette.text
                                font.pixelSize: 14
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }

                            Text {
                                text: rowItem.rowCountText
                                color: themePalette.muted
                                font.pixelSize: 12
                                font.weight: Font.DemiBold
                            }
                        }
                    }

                    // ----- tweak row -----
                    Rectangle {
                        id: tweakCard
                        visible: rowItem.rowKind === 1
                        anchors.fill: parent
                        anchors.leftMargin: 26
                        radius: 8
                        color: rowHover.containsMouse
                               ? themePalette.surfaceHover : "transparent"

                        MouseArea {
                            id: rowHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: exportController.setTweak(
                                rowItem.rowGroup, rowItem.rowTweak, !rowItem.rowChecked)
                        }

                        Row {
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.left: parent.left
                            anchors.leftMargin: 8
                            width: Math.max(0, tweakCard.width - 16)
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
                                width: Math.max(0, parent.width - 28)
                                text: rowItem.rowLabel
                                color: themePalette.text
                                font.pixelSize: 13
                                elide: Text.ElideRight
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            Text {
                Layout.fillWidth: true
                text: qsTr("%1 of %2 selected").arg(
                    exportController.selectedCount).arg(exportController.totalCount)
                color: themePalette.muted
                font.pixelSize: 12
                font.weight: Font.DemiBold
            }

            Rectangle {
                Layout.preferredWidth: cancelLabel.implicitWidth + 32
                Layout.preferredHeight: 42
                radius: 12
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

            Rectangle {
                Layout.preferredWidth: exportLabel.implicitWidth + 32
                Layout.preferredHeight: 42
                radius: 12
                opacity: exportController.canExport ? 1.0 : 0.45
                color: exportHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: exportLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: exportText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: exportHover
                    anchors.fill: parent
                    enabled: exportController.canExport
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: exportController.accept()
                }
            }
        }
    }
}
