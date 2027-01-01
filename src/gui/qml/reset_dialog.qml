// Restore Defaults section picker, shown inside the bottom card (the card
// header carries the title).
// Context: resetController (pages/canRestore/allSelected/selectAllText/
// summaryText/warningText/restoreText/cancelText), themePalette.
// Emits: done(int) — 1 = restore, 0 = cancel, -1 = closed.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: "transparent"

    signal done(int result)

    Keys.onEscapePressed: (event) => {
        root.done(0)
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 16

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            radius: 12
            color: selectAllHover.containsMouse
                   ? themePalette.surfaceHover : "transparent"

            Rectangle {
                id: allToggle
                anchors.left: parent.left
                anchors.leftMargin: 4
                anchors.verticalCenter: parent.verticalCenter
                width: 36
                height: 20
                radius: 10
                color: resetController.allSelected
                       ? themePalette.accent : themePalette.chip
                border.width: 1
                border.color: resetController.allSelected
                              ? themePalette.accent : themePalette.border

                Rectangle {
                    width: 14
                    height: 14
                    radius: 7
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: resetController.allSelected ? 19 : 3
                    color: resetController.allSelected
                           ? themePalette.onAccent : themePalette.muted
                    Behavior on anchors.leftMargin { NumberAnimation { duration: 120 } }
                }
            }

            Text {
                anchors.left: parent.left
                anchors.leftMargin: 52
                anchors.verticalCenter: parent.verticalCenter
                text: resetController.selectAllText
                color: themePalette.text
                font.pixelSize: 14
            }
            MouseArea {
                id: selectAllHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: resetController.toggleAll()
            }
        }

        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical: AppScrollBar {
                parent: scroll
                x: scroll.width - width
                y: scroll.topPadding
                height: scroll.availableHeight
            }

            ColumnLayout {
                width: scroll.availableWidth
                spacing: 10

                Repeater {
                    model: resetController.pages
                    delegate: Rectangle {
                        id: pageRow
                        required property var modelData
                        Layout.fillWidth: true
                        Layout.preferredHeight: 60
                        radius: 12
                        color: modelData.selected
                               ? themePalette.chip
                               : (rowHover.containsMouse
                                  ? themePalette.chip : themePalette.card)
                        border.width: 1
                        border.color: modelData.selected
                                      ? themePalette.accent : themePalette.border

                        Image {
                            anchors.left: parent.left
                            anchors.leftMargin: 14
                            anchors.verticalCenter: parent.verticalCenter
                            width: 26
                            height: 26
                            source: pageRow.modelData.icon
                                    ? qmlIcons.url(pageRow.modelData.icon,
                                                   pageRow.modelData.selected
                                                   ? themePalette.accent
                                                   : themePalette.text, 26)
                                    : ""
                            sourceSize.width: 26
                            sourceSize.height: 26
                            fillMode: Image.PreserveAspectFit
                        }
                        Text {
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: 52
                            anchors.rightMargin: 44
                            text: pageRow.modelData.label
                            color: pageRow.modelData.selected
                                   ? themePalette.accent : themePalette.text
                            font.pixelSize: 15
                            elide: Text.ElideRight
                        }
                        Text {
                            visible: pageRow.modelData.selected
                            anchors.right: parent.right
                            anchors.rightMargin: 16
                            anchors.verticalCenter: parent.verticalCenter
                            text: "✓"
                            color: themePalette.accent
                            font.pixelSize: 16
                            font.weight: Font.Bold
                        }
                        MouseArea {
                            id: rowHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: resetController.togglePage(
                                pageRow.modelData.index,
                                !pageRow.modelData.selected)
                        }
                    }
                }
            }
        }

        Text {
            Layout.fillWidth: true
            text: resetController.summaryText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: warningRow.implicitHeight + 24
            radius: 8
            color: themePalette.chip
            border.width: 1
            border.color: themePalette.warning

            RowLayout {
                id: warningRow
                anchors.fill: parent
                anchors.margins: 12
                spacing: 10

                Image {
                    width: 22
                    height: 22
                    source: qmlIcons.url(":/icon/cable.svg", themePalette.warning, 22)
                    sourceSize.width: 22
                    sourceSize.height: 22
                    fillMode: Image.PreserveAspectFit
                    Layout.alignment: Qt.AlignTop
                }

                Text {
                    Layout.fillWidth: true
                    text: resetController.warningText
                    color: themePalette.warning
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Rectangle {
                width: cancelLabel.implicitWidth + 36
                height: 48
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
                    text: resetController.cancelText
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.done(0)
                }
            }

            Item { Layout.fillWidth: true }

            Rectangle {
                id: restoreButton
                width: restoreLabel.implicitWidth + 36
                height: 48
                radius: 14
                enabled: resetController.canRestore
                opacity: enabled ? 1.0 : 0.5
                color: !enabled
                       ? themePalette.chip
                       : (restoreHover.containsMouse
                          ? themePalette.accentHover : themePalette.accent)

                Text {
                    id: restoreLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: resetController.restoreText
                    color: restoreButton.enabled
                           ? themePalette.onAccent : themePalette.muted
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: restoreHover
                    anchors.fill: parent
                    enabled: restoreButton.enabled
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.done(1)
                }
            }
        }
    }
}
