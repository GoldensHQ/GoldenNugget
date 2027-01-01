// Icon Themes page: hint, action buttons and the virtualized theme list.
// Context properties set by src/gui/ios/icon_themes_qml.py:
//   themePalette, iconThemeModel, iconThemesController, iconVersion,
//   emptyHint, hintText, addIconText, downloadPacksText, appsOnIphoneText.
// Model roles: rowKey (bundle id), rowTitle, rowSubtitle, hasIcon.

import QtQuick
import QtQuick.Controls

Item {
    id: root

    Text {
        id: hint
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.margins: 16
        text: hintText
        color: themePalette.muted
        font.pixelSize: 13
        wrapMode: Text.WordWrap
    }

    Row {
        id: actions
        anchors.top: hint.bottom
        anchors.left: parent.left
        anchors.topMargin: 10
        anchors.leftMargin: 16
        spacing: 8

        Repeater {
            model: [
                { label: addIconText, primary: true, action: "add" },
                { label: downloadPacksText, primary: false, action: "download" },
                { label: appsOnIphoneText, primary: false, action: "apps" }
            ]

            delegate: Rectangle {
                width: actionLabel.implicitWidth + 36
                height: 42
                radius: 12
                color: modelData.primary
                       ? (actionHover.containsMouse
                          ? themePalette.accentHover : themePalette.accent)
                       : (actionHover.containsMouse
                          ? themePalette.surfaceHover : themePalette.card)
                border.width: modelData.primary ? 0 : 1
                border.color: themePalette.border

                Text {
                    id: actionLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: modelData.label
                    color: modelData.primary
                           ? themePalette.onAccent : themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }

                MouseArea {
                    id: actionHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        if (modelData.action === "add")
                            iconThemesController.addIcon()
                        else if (modelData.action === "download")
                            iconThemesController.downloadPacks()
                        else
                            iconThemesController.appsOnIphone()
                    }
                }
            }
        }
    }

    ListView {
        id: list
        anchors.top: actions.bottom
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.topMargin: 10
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        clip: true
        model: iconThemeModel
        spacing: 0
        reuseItems: true
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 400

        ScrollBar.vertical: AppScrollBar {}

        footer: Item {
            width: list.width
            height: bottomInset
        }

        // One wheel notch scrolls further than the stock Flickable step.
        SmoothWheel {
            flickable: list
        }

        delegate: Item {
            width: ListView.view ? ListView.view.width : 0
            height: card.height + 8

            // ----- theme card -----
            Rectangle {
                id: card
                x: 0
                width: parent.width
                height: Math.max(76, cardRow.implicitHeight + 20)
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Row {
                    id: cardRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 14
                    anchors.rightMargin: 12
                    spacing: 12

                    Rectangle {
                        id: iconBox
                        width: 56
                        height: 56
                        radius: 12
                        color: themePalette.chip
                        anchors.verticalCenter: parent.verticalCenter

                        Image {
                            anchors.centerIn: parent
                            width: 52
                            height: 52
                            fillMode: Image.PreserveAspectFit
                            cache: false
                            sourceSize.width: 52
                            sourceSize.height: 52
                            source: hasIcon
                                    ? "image://icontheme/" + rowKey + "?v=" + iconVersion
                                    : ""
                        }
                        Text {
                            visible: !hasIcon
                            anchors.centerIn: parent
                            text: "?"
                            color: themePalette.muted
                            font.pixelSize: 20
                        }
                    }

                    Column {
                        id: textBlock
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.max(60, card.width - 30 - deleteButton.width - 56 - 12)
                        spacing: 2

                        Text {
                            text: rowTitle
                            color: themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                            width: textBlock.width
                        }
                        Text {
                            text: rowSubtitle
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            width: textBlock.width
                        }
                    }

                    Item {
                        id: deleteButton
                        width: 32
                        height: 32
                        anchors.verticalCenter: parent.verticalCenter

                        Rectangle {
                            anchors.fill: parent
                            radius: 12
                            color: deleteMouse.containsMouse
                                   ? themePalette.error
                                   : themePalette.surfaceHover
                        }
                        Text {
                            anchors.centerIn: parent
                            text: "\u2715"
                            color: deleteMouse.containsMouse
                                   ? themePalette.onAccent
                                   : themePalette.muted
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: deleteMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: iconThemeModel.remove(index)
                        }
                    }
                }
            }
        }
    }

    // ----- empty state -----
    Text {
        visible: list.count === 0
        anchors.centerIn: list
        width: list.width - 60
        text: emptyHint
        color: themePalette.muted
        font.pixelSize: 14
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
    }
}
