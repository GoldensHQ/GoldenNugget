// Installed-app picker ("Apps on iPhone") for the Icon Themes page.
// Context properties set by src/gui/dialogs/app_list_dialog.py:
//   themePalette, appListModel (filtered), appListController, titleText,
//   filterPlaceholder, exportText, addText, closeText.
// The app icons are served by an image provider as image://appicon/<bundle id>.

import QtQuick
import QtQuick.Controls

Rectangle {
    id: root
    color: themePalette.elevated

    Column {
        id: header
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 16
        spacing: 8

        Text {
            width: parent.width
            text: titleText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
        }

        Text {
            width: parent.width
            text: appListController.statusText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        TextField {
            id: filterField
            width: parent.width
            visible: appListController.filterVisible
            placeholderText: filterPlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            onTextChanged: appListController.setFilter(text)
            background: Rectangle {
                color: themePalette.input
                radius: 10
                border.width: 1
                border.color: themePalette.border
            }
        }
    }

    ListView {
        id: list
        anchors.top: header.bottom
        anchors.bottom: buttons.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 16
        anchors.topMargin: 8
        anchors.bottomMargin: 10
        clip: true
        model: appListModel
        spacing: 6
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 400

        ScrollBar.vertical: AppScrollBar {}

        // One wheel notch scrolls further than the stock Flickable step.
        SmoothWheel {
            flickable: list
        }

        delegate: Rectangle {
            width: list.width
            height: 76
            radius: 12
            color: list.currentIndex === index
                   ? themePalette.chip
                   : (rowHover.containsMouse
                      ? themePalette.surfaceHover : "transparent")
            border.width: 1
            border.color: list.currentIndex === index
                          ? themePalette.accent : themePalette.border

            Row {
                anchors.fill: parent
                anchors.margins: 10
                spacing: 10

                Rectangle {
                    width: 52
                    height: 52
                    radius: 12
                    color: themePalette.chip
                    anchors.verticalCenter: parent.verticalCenter

                    Image {
                        anchors.fill: parent
                        anchors.margins: 4
                        fillMode: Image.PreserveAspectFit
                        cache: false
                        sourceSize.width: 44
                        sourceSize.height: 44
                        source: hasIcon
                                ? "image://appicon/" + bundleId
                                : ""
                    }
                    Text {
                        visible: !hasIcon
                        anchors.centerIn: parent
                        text: "?"
                        color: themePalette.muted
                        font.pixelSize: 18
                    }
                }

                Column {
                    width: parent.width - 52 - 10
                    anchors.verticalCenter: parent.verticalCenter
                    spacing: 2

                    Text {
                        width: parent.width
                        text: displayName
                        color: themePalette.text
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                    Text {
                        width: parent.width
                        text: bundleId
                        color: themePalette.muted
                        font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                }
            }

            MouseArea {
                id: rowHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: list.currentIndex = index
                onDoubleClicked: appListController.addRow(index)
            }
        }
    }

    // ----- footer buttons -----
    Item {
        id: buttons
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        anchors.margins: 16
        height: 46

        Rectangle {
            id: exportBtn
            anchors.left: parent.left
            anchors.verticalCenter: parent.verticalCenter
            width: exportLabel.implicitWidth + 32
            height: 42
            radius: 12
            enabled: appListController.canExport
            opacity: enabled ? 1.0 : 0.5
            color: exportHover.containsMouse
                   ? themePalette.surfaceHover : themePalette.card
            border.width: 1
            border.color: themePalette.border

            Text {
                id: exportLabel
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: exportText
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: exportHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: appListController.exportJson()
            }
        }

        Rectangle {
            id: closeBtn
            anchors.right: parent.right
            anchors.verticalCenter: parent.verticalCenter
            width: closeLabel.implicitWidth + 32
            height: 42
            radius: 12
            color: closeHover.containsMouse
                   ? themePalette.surfaceHover : themePalette.card
            border.width: 1
            border.color: themePalette.border

            Text {
                id: closeLabel
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: closeText
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: closeHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: appListController.closeDialog()
            }
        }

        Rectangle {
            anchors.right: closeBtn.left
            anchors.rightMargin: 8
            anchors.verticalCenter: parent.verticalCenter
            width: addLabel.implicitWidth + 32
            height: 42
            radius: 12
            enabled: list.currentIndex >= 0
            opacity: enabled ? 1.0 : 0.5
            color: addHover.containsMouse
                   ? themePalette.accentHover : themePalette.accent

            Text {
                id: addLabel
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: addText
                color: themePalette.onAccent
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: addHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: appListController.addRow(list.currentIndex)
            }
        }
    }
}
