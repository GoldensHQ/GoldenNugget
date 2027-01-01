// Presets menu shown in the bottom card.
// presetsMenuController comes from src/gui/ios/presets_menu.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root
    property bool fitHeight: true

    readonly property int rowHeight: 58
    readonly property int listHeight: Math.min(360,
        Math.max(0, presetsMenuController.rows.length * (rowHeight + 6)))
    implicitHeight: content.implicitHeight

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: 10

        Text {
            Layout.fillWidth: true
            visible: presetsMenuController.rows.length > 0
            text: qsTr("Select a preset to load it. Delete removes it from this computer.")
            color: themePalette.muted
            font.pixelSize: 12
            wrapMode: Text.WordWrap
        }

        ListView {
            id: presetList
            Layout.fillWidth: true
            Layout.preferredHeight: root.listHeight
            visible: presetsMenuController.rows.length > 0
            clip: true
            spacing: 6
            model: presetsMenuController.rows
            boundsBehavior: Flickable.StopAtBounds
            ScrollBar.vertical: AppScrollBar {}
            SmoothWheel { flickable: presetList }

            delegate: Rectangle {
                id: presetRow
                required property var modelData

                width: presetList.width
                height: root.rowHeight
                radius: 12
                color: rowMouse.containsMouse
                       ? themePalette.surfaceHover : themePalette.input
                border.width: modelData.active ? 1 : 0
                border.color: themePalette.accent

                MouseArea {
                    id: rowMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: presetsMenuController.load(presetRow.modelData.name)
                }

                RowLayout {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 12
                    anchors.rightMargin: 8
                    spacing: 10

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Text {
                            Layout.fillWidth: true
                            text: presetRow.modelData.name
                            color: themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Text {
                            Layout.fillWidth: true
                            visible: text.length > 0
                            text: presetRow.modelData.subtitle
                            color: themePalette.muted
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                    }

                    Rectangle {
                        visible: presetRow.modelData.active
                        Layout.preferredHeight: 24
                        Layout.preferredWidth: activeLabel.implicitWidth + 16
                        radius: 12
                        color: themePalette.chip
                        border.width: 1
                        border.color: themePalette.accent

                        Text {
                            id: activeLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: qsTr("Active")
                            color: themePalette.accent
                            font.pixelSize: 11
                            font.weight: Font.DemiBold
                        }
                    }

                    Rectangle {
                        Layout.preferredHeight: 30
                        Layout.preferredWidth: deleteLabel.implicitWidth + 18
                        radius: 8
                        color: deleteMouse.containsMouse
                               ? themePalette.surfaceHover : themePalette.chip
                        border.width: 1
                        border.color: themePalette.border

                        Text {
                            id: deleteLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: qsTr("Delete")
                            color: themePalette.dangerText
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }

                        MouseArea {
                            id: deleteMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: presetsMenuController.remove(presetRow.modelData.name)
                        }
                    }
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: presetsMenuController.rows.length === 0
            text: qsTr("No saved presets yet. Open Manage all presets to save the current configuration.")
            color: themePalette.muted
            font.pixelSize: 13
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 44
            radius: 14
            color: manageMouse.containsMouse
                   ? themePalette.accentHover : themePalette.accent

            Text {
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: qsTr("Manage all presets")
                color: themePalette.onAccent
                font.pixelSize: 14
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: manageMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: presetsMenuController.manage()
            }
        }
    }
}
