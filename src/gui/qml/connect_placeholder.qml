// Full-screen "no device connected" placeholder.
// connectController comes from src/gui/ios/connect_placeholder.py.

import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Rectangle {
    id: root
    property bool nativeActions: false
    color: themePalette.bg
    signal slotChanged()
    readonly property real slotTop: nativeSlot.y + nativeSlot.parent.y
    onSlotTopChanged: slotChanged()
    onWidthChanged: slotChanged()

    ColumnLayout {
        anchors.centerIn: parent
        width: Math.min(parent.width - 80, 420)
        spacing: 18

        Image {
            Layout.alignment: Qt.AlignHCenter
            source: qmlIcons.url(":/icon/phone.svg", themePalette.muted, 120)
            sourceSize.width: 120
            sourceSize.height: 120
            Layout.preferredWidth: 120
            Layout.preferredHeight: 120
            fillMode: Image.PreserveAspectFit
        }

        Text {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: connectController.title
            color: themePalette.text
            font.pixelSize: 22
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            horizontalAlignment: Text.AlignHCenter
            text: connectController.message
            color: themePalette.muted
            font.pixelSize: 14
            wrapMode: Text.WordWrap
        }

        Item {
            id: nativeSlot
            visible: root.nativeActions
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredHeight: 94
            Layout.preferredWidth: parent.width
        }

        ActionSurface {
            id: refreshButton
            visible: !root.nativeActions
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: 200
            Layout.preferredHeight: 44
            originalRadius: 14
            color: !connectController.busy && refreshArea.containsMouse
                   ? themePalette.accentHover
                   : connectController.busy
                     ? themePalette.track
                     : themePalette.accent
            opacity: connectController.busy ? 0.7 : 1.0

            Text {
                anchors.centerIn: parent
                text: connectController.refreshLabel
                color: connectController.busy
                       ? themePalette.muted : themePalette.onAccent
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: refreshArea
                anchors.fill: parent
                hoverEnabled: true
                enabled: !connectController.busy
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: connectController.refresh()
            }
        }

        Basic.Button {
            id: browseButton
            visible: !root.nativeActions
            Layout.alignment: Qt.AlignHCenter
            Layout.preferredWidth: Math.max(200, implicitContentWidth + 32)
            Layout.preferredHeight: 44
            text: connectController.continueLabel
            hoverEnabled: true
            onClicked: connectController.continueWithoutPhone()

            background: Rectangle {
                radius: themePalette.metrics.card
                color: browseButton.down || browseButton.hovered
                       ? themePalette.surfaceHover : themePalette.card
                border.color: browseButton.visualFocus ? themePalette.accent : themePalette.border
            }
            contentItem: Text {
                text: browseButton.text
                color: themePalette.text
                font.pixelSize: 15
                font.weight: Font.Medium
                horizontalAlignment: Text.AlignHCenter
                verticalAlignment: Text.AlignVCenter
            }
            HoverHandler { cursorShape: Qt.PointingHandCursor }
        }
    }
}
