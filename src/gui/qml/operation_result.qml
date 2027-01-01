// Persistent, dismissible result shared by Home and Apply.
// resultController comes from src/gui/ios/operation_result.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    radius: 16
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

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            radius: 12
            color: expandArea.containsMouse
                   ? themePalette.surfaceHover : themePalette.elevated
            border.width: 1
            border.color: themePalette.border

            Text {
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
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
            id: detailsScroll
            visible: resultController.expanded
            Layout.fillWidth: true
            Layout.preferredHeight: 120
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
                    radius: 8
                }
            }
        }

        ScrollView {
            id: logScroll
            visible: resultController.expanded
            Layout.fillWidth: true
            Layout.preferredHeight: 160
            clip: true
            ScrollBar.horizontal: AppScrollBar {
                parent: logScroll
                orientation: Qt.Horizontal
                x: logScroll.leftPadding
                y: logScroll.height - height
                width: logScroll.availableWidth
            }
            ScrollBar.vertical: AppScrollBar {
                parent: logScroll
                x: logScroll.width - width
                y: logScroll.topPadding
                height: logScroll.availableHeight
            }

            TextArea {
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
                    radius: 8
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Rectangle {
                visible: resultController.expanded
                Layout.preferredWidth: logLabel.implicitWidth + 28
                Layout.preferredHeight: 36
                radius: 10
                color: logArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: logLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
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

            Rectangle {
                Layout.preferredWidth: dismissLabel.implicitWidth + 28
                Layout.preferredHeight: 44
                radius: 12
                color: dismissArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: dismissLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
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
