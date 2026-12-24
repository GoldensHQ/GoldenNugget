// Persistent, dismissible result shared by Home and Apply.
// resultController comes from src/gui/ios/operation_result.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    radius: themePalette.original ? 16 : themePalette.metrics.card
    color: themePalette.card
    border.width: 1
    border.color: themePalette.border
    implicitHeight: content.implicitHeight + 24

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.margins: 12
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: resultController.titleText
            color: resultController.success
                   ? themePalette.success : themePalette.error
            font.pixelSize: 16
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            text: resultController.summaryText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        Rectangle {
            visible: resultController.findMyVisible
            Layout.fillWidth: true
            implicitHeight: findMyRow.implicitHeight + 24
            radius: 12
            color: themePalette.chip

            RowLayout {
                id: findMyRow
                anchors.fill: parent
                anchors.margins: 12
                spacing: 12

                Image {
                    Layout.alignment: Qt.AlignTop
                    source: qmlIcons.url(":/icon/find-my.svg",
                                         themePalette.success, 40)
                    sourceSize.width: 40
                    sourceSize.height: 40
                    Layout.preferredWidth: 40
                    Layout.preferredHeight: 40
                    fillMode: Image.PreserveAspectFit
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 4

                    Text {
                        Layout.fillWidth: true
                        text: resultController.findMyTitle
                        color: themePalette.text
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                    }
                    Text {
                        Layout.fillWidth: true
                        text: resultController.findMyDescription
                        color: themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }

        ActionSurface {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            originalRadius: 12
            color: expandArea.containsMouse
                   ? themePalette.surfaceHover : themePalette.elevated
            border.width: 1
            border.color: themePalette.border

            Text {
                anchors.centerIn: parent
                text: resultController.expandLabel
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: expandArea
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: resultController.toggleExpanded()
            }
        }

        ScrollView {
            visible: resultController.expanded
            Layout.fillWidth: true
            Layout.preferredHeight: 120
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            TextArea {
                implicitHeight: contentHeight + topPadding + bottomPadding
                readOnly: true
                text: resultController.detailsText
                color: themePalette.text
                font.pixelSize: 12
                wrapMode: TextArea.WrapAnywhere
                selectByMouse: true
                background: Rectangle {
                    color: themePalette.input
                    border.width: 1
                    border.color: themePalette.border
                    radius: themePalette.metrics.small
                }
            }
        }

        ScrollView {
            visible: resultController.expanded
            Layout.fillWidth: true
            Layout.preferredHeight: 160
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            TextArea {
                implicitHeight: contentHeight + topPadding + bottomPadding
                readOnly: true
                text: resultController.logText
                color: themePalette.text
                font.pixelSize: 12
                wrapMode: TextArea.WrapAnywhere
                selectByMouse: true
                background: Rectangle {
                    color: themePalette.input
                    border.width: 1
                    border.color: themePalette.border
                    radius: themePalette.metrics.small
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            ActionSurface {
                visible: resultController.expanded
                Layout.preferredWidth: logLabel.implicitWidth + 28
                Layout.preferredHeight: 36
                originalRadius: 10
                color: logArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: logLabel
                    anchors.centerIn: parent
                    text: resultController.logsLabel
                    color: themePalette.text
                    font.pixelSize: 13
                }
                MouseArea {
                    id: logArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: resultController.openLogs()
                }
            }

            Item { Layout.fillWidth: true }

            ActionSurface {
                Layout.preferredWidth: dismissLabel.implicitWidth + 28
                Layout.preferredHeight: 44
                originalRadius: 12
                color: dismissArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: dismissLabel
                    anchors.centerIn: parent
                    text: resultController.dismissLabel
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: dismissArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: resultController.dismiss()
                }
            }
        }
    }
}
