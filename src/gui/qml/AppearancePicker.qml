// Lightweight previews use the same resolved tokens as the full pages.
import QtQuick
import QtQuick.Controls.Basic as Basic
import QtQuick.Layouts

Column {
    id: picker
    readonly property var stateData: settingsController.appearance
    readonly property var labels: stateData.labels
    readonly property var metrics: themePalette.metrics
    topPadding: 8
    spacing: 12

    component Choice: Basic.Button {
        id: choice
        property bool selected: false
        implicitHeight: 34
        implicitWidth: caption.implicitWidth + 26
        hoverEnabled: true
        Accessible.checked: selected
        background: Rectangle {
            radius: picker.metrics.small
            color: choice.selected ? themePalette.accent
                   : choice.hovered ? themePalette.surfaceHover : themePalette.card
            border.width: choice.visualFocus ? 2 : 1
            border.color: choice.visualFocus ? themePalette.text
                          : choice.selected ? themePalette.accent : themePalette.border
            Behavior on color { ColorAnimation { duration: picker.metrics.duration } }
        }
        contentItem: Text {
            id: caption
            text: choice.text
            color: choice.selected ? themePalette.onAccent : themePalette.text
            horizontalAlignment: Text.AlignHCenter
            verticalAlignment: Text.AlignVCenter
            font.pixelSize: 13
            font.weight: Font.Medium
            elide: Text.ElideRight
        }
        HoverHandler { cursorShape: Qt.PointingHandCursor }
    }

    RowLayout {
        width: parent.width
        spacing: 8
        Text {
            text: picker.labels.theme
            font.pixelSize: 17
            font.weight: Font.DemiBold
            color: themePalette.text
        }
        Item { Layout.fillWidth: true }
        Choice {
            objectName: "autoTheme"
            text: picker.labels.auto + " · " + picker.stateData.detected
            selected: picker.stateData.auto
            onClicked: settingsController.selectTheme(selected ? picker.stateData.selected : "auto")
        }
        Choice {
            objectName: "resetAppearance"
            text: picker.labels.reset
            onClicked: settingsController.resetAppearance()
        }
    }

    Grid {
        id: grid
        width: parent.width
        spacing: 10
        columns: Math.max(1, Math.min(picker.stateData.options.length, Math.floor((width + spacing) / 160)))

        Repeater {
            model: picker.stateData.options.length
            delegate: Basic.Button {
                id: tile
                required property int index
                readonly property var profile: picker.stateData.options[index]
                readonly property var m: profile.metrics
                readonly property bool selected: profile.key === picker.stateData.selected
                objectName: "profile-" + profile.key
                width: (grid.width - grid.spacing * (grid.columns - 1)) / grid.columns
                height: 122
                padding: 0
                hoverEnabled: true
                Accessible.name: profile.name
                Accessible.checked: selected
                onClicked: settingsController.selectTheme(profile.key)
                HoverHandler { cursorShape: Qt.PointingHandCursor }

                background: Rectangle {
                    radius: picker.metrics.card
                    color: tile.hovered ? themePalette.surfaceHover : themePalette.card
                    border.width: tile.selected || tile.visualFocus ? 2 : 1
                    border.color: tile.visualFocus ? themePalette.text
                                  : tile.selected ? themePalette.accent : themePalette.border
                    Behavior on border.color { ColorAnimation { duration: picker.metrics.duration } }
                }
                contentItem: Item {
                    Rectangle {
                        id: preview
                        x: 9
                        y: 9
                        width: parent.width - 18
                        height: 78
                        color: tile.profile.bg
                        radius: Math.min(10, tile.m.card)
                        border.color: tile.profile.border
                        clip: true

                        Rectangle {
                            x: 8; y: 8
                            width: parent.width - 16; height: 13
                            radius: tile.m.small / 2
                            color: tile.profile.chip
                            Rectangle {
                                x: 5; y: 5; width: parent.width * 0.3; height: 3
                                radius: 1.5; color: tile.profile.muted
                            }
                            Row {
                                anchors.right: parent.right
                                anchors.rightMargin: 5
                                anchors.verticalCenter: parent.verticalCenter
                                spacing: 3
                                Repeater {
                                    model: 3
                                    Rectangle { width: 4; height: 4; radius: 2; color: tile.profile.muted }
                                }
                            }
                        }
                        Rectangle {
                            x: 8; y: 26
                            width: parent.width - 16; height: 25
                            radius: tile.m.card / 2
                            color: tile.profile.card
                            border.width: tile.m.outline
                            border.color: tile.profile.border
                            Column {
                                x: 7; y: 7; spacing: 4
                                Rectangle { width: preview.width * 0.34; height: 4; radius: 2; color: tile.profile.ink }
                                Rectangle { width: preview.width * 0.22; height: 3; radius: 1; color: tile.profile.muted }
                            }
                            Rectangle {
                                anchors.right: parent.right
                                anchors.rightMargin: 6
                                anchors.verticalCenter: parent.verticalCenter
                                width: tile.m.toggleWidth / 2; height: tile.m.toggleHeight / 2
                                radius: tile.m.toggleRadius / 2
                                color: tile.profile.accent
                                Rectangle {
                                    width: tile.m.knob / 2; height: width; radius: Math.min(width / 2, parent.radius)
                                    anchors.right: parent.right
                                    anchors.rightMargin: (parent.height - height) / 2
                                    anchors.verticalCenter: parent.verticalCenter
                                    color: tile.profile.bg
                                }
                            }
                        }
                        Rectangle {
                            x: 8; y: 56; width: parent.width * 0.4; height: 14
                            radius: tile.m.button / 2; color: tile.profile.accent
                        }
                        Rectangle {
                            anchors.right: parent.right; anchors.rightMargin: 8
                            y: 56; width: parent.width * 0.3; height: 14
                            radius: tile.m.button / 2; color: tile.profile.chip
                        }
                    }
                    Text {
                        anchors.top: preview.bottom
                        anchors.topMargin: 7
                        width: parent.width - 8
                        anchors.horizontalCenter: parent.horizontalCenter
                        horizontalAlignment: Text.AlignHCenter
                        text: tile.profile.name
                        color: themePalette.text
                        font.pixelSize: 13
                        font.weight: tile.selected ? Font.DemiBold : Font.Normal
                        elide: Text.ElideRight
                    }
                }
            }
        }
    }

    RowLayout {
        width: parent.width
        spacing: 6
        Text {
            Layout.fillWidth: true
            text: picker.labels.mode
            color: themePalette.text
            font.pixelSize: 15
            font.weight: Font.DemiBold
        }
        Repeater {
            model: ["light", "dark", "system"]
            Choice {
                required property string modelData
                objectName: "mode-" + modelData
                text: picker.labels[modelData]
                selected: picker.stateData.mode === modelData
                onClicked: settingsController.selectMode(modelData)
            }
        }
    }
    Item { width: 1; height: 1 }
}
