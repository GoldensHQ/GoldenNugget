// Floating dock (QML port of the old LiquidDock widget).
// Context: dockController, themePalette, qmlIcons.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    property bool vertical: false
    property string edge: "bottom"
    property bool expanded: true
    property var items: []
    property bool popupVisible: false
    property string popupTitle: ""
    property var popupItems: []
    property rect dockGeometry: Qt.rect(dock.x, dock.y, dock.width, dock.height)
    property Item backdrop: null
    // Device entry: the first dock item, opening the device drawer.
    property string deviceLabel: "Connect device"
    property string deviceIcon: ""
    property bool deviceConnected: false

    signal navigateRequested(int page)
    signal presetsRequested()
    signal moreRequested()
    signal settingsRequested()
    signal popupEntryClicked(int index)
    signal deviceRequested()
    signal deviceHovered(bool hovered)

    component DockEntry: Rectangle {
        id: entry
        required property var modelData
        property bool vertical: root.vertical

        implicitWidth: vertical ? 50 : Math.max(52, entryRow.implicitWidth + 20)
        implicitHeight: vertical ? 46 : 42
        radius: themePalette.metrics.button
        color: entryMouse.containsMouse
               ? themePalette.surfaceHover
               : modelData.selected ? themePalette.chip : "transparent"

        SelectionMark { selected: entry.modelData.selected }

        Row {
            id: entryRow
            anchors.centerIn: parent
            spacing: 7

            Image {
                anchors.verticalCenter: parent.verticalCenter
                source: modelData.icon.length > 0
                        ? qmlIcons.url(modelData.icon, themePalette.text, 24) : ""
                sourceSize.width: 24
                sourceSize.height: 24
            }

            Text {
                visible: !entry.vertical && root.expanded
                text: entry.modelData.label
                color: themePalette.text
                font.pixelSize: 13
                font.weight: modelData.selected ? Font.DemiBold : Font.Medium
            }
        }

        MouseArea {
            id: entryMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: {
                if (entry.modelData.key === "presets") {
                    root.presetsRequested()
                } else if (entry.modelData.page !== undefined && entry.modelData.page !== null) {
                    root.navigateRequested(entry.modelData.page)
                }
            }
        }
    }

    component UtilityEntry: Rectangle {
        id: utility
        required property string label
        required property string iconPath
        signal activated()

        implicitWidth: root.vertical ? 50 : Math.max(46, utilityRow.implicitWidth + 20)
        implicitHeight: root.vertical ? 46 : 42
        radius: themePalette.metrics.button
        color: utilityMouse.containsMouse ? themePalette.surfaceHover : "transparent"

        Row {
            id: utilityRow
            anchors.centerIn: parent
            spacing: 7

            Image {
                anchors.verticalCenter: parent.verticalCenter
                source: qmlIcons.url(utility.iconPath, themePalette.text, 22)
                sourceSize.width: 22
                sourceSize.height: 22
            }

            Text {
                visible: !root.vertical && root.expanded
                text: utility.label
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.Medium
            }
        }

        MouseArea {
            id: utilityMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: utility.activated()
        }
    }

    // Device entry: the first dock item, opening the device drawer.
    component DeviceEntry: Rectangle {
        id: deviceEntry
        objectName: "deviceDockEntry"

        implicitWidth: root.vertical ? 50 : Math.max(120, deviceRow.implicitWidth + 20)
        implicitHeight: root.vertical ? 46 : 42
        radius: themePalette.metrics.button
        color: deviceMouse.containsMouse
               ? themePalette.surfaceHover : "transparent"

        Row {
            id: deviceRow
            anchors.centerIn: parent
            spacing: 7

            Image {
                anchors.verticalCenter: parent.verticalCenter
                source: root.deviceIcon.length > 0
                        ? qmlIcons.url(root.deviceIcon, themePalette.text, 22) : ""
                sourceSize.width: 22
                sourceSize.height: 22
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                visible: !root.vertical
                text: root.deviceLabel
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
                width: Math.min(implicitWidth, 150)
                elide: Text.ElideRight
            }

            // Connected indicator: a quiet dot, not another label.
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                visible: root.deviceConnected
                width: 7
                height: 7
                radius: 3.5
                color: themePalette.success
            }
        }

        Accessible.role: Accessible.Button
        Accessible.name: root.deviceLabel

        MouseArea {
            id: deviceMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.deviceRequested()
            onContainsMouseChanged: root.deviceHovered(containsMouse)
        }
    }

    Rectangle {
        id: dock
        width: root.vertical ? 64 : dockRow.implicitWidth + 16
        height: root.vertical ? dockColumn.implicitHeight + 16 : 56
        radius: themePalette.metrics.dock
        color: "transparent"

        GlassSurface {
            anchors.fill: parent
            radius: parent.radius
            source: root.backdrop
        }

        anchors.horizontalCenter: root.vertical ? undefined : parent.horizontalCenter
        anchors.verticalCenter: root.vertical ? parent.verticalCenter : undefined
        anchors.bottom: root.vertical || root.edge === "top"
                         ? undefined : parent.bottom
        anchors.top: root.vertical || root.edge !== "top"
                      ? undefined : parent.top
        anchors.left: root.vertical ? parent.left : undefined
        anchors.right: root.vertical && root.edge === "right"
                       ? parent.right : undefined
        anchors.margins: 12

        Row {
            id: dockRow
            visible: !root.vertical
            anchors.centerIn: parent
            spacing: 3

            DeviceEntry { }

            Repeater {
                model: root.items
                delegate: DockEntry { }
            }

            UtilityEntry {
                label: "More"
                iconPath: ":/icon/globe.svg"
                onActivated: root.moreRequested()
            }

            UtilityEntry {
                label: "Settings"
                iconPath: ":/icon/gear.svg"
                onActivated: root.settingsRequested()
            }
        }

        Column {
            id: dockColumn
            visible: root.vertical
            anchors.centerIn: parent
            spacing: 3

            DeviceEntry { }

            Repeater {
                model: root.items
                delegate: DockEntry { }
            }

            UtilityEntry {
                label: "More"
                iconPath: ":/icon/globe.svg"
                onActivated: root.moreRequested()
            }

            UtilityEntry {
                label: "Settings"
                iconPath: ":/icon/gear.svg"
                onActivated: root.settingsRequested()
            }
        }
    }

    Rectangle {
        id: popup
        visible: root.popupVisible
        width: 300
        height: Math.min(520, popupColumn.implicitHeight + 24)
        color: "transparent"

        GlassSurface {
            anchors.fill: parent
            radius: themePalette.metrics.menu
            source: root.backdrop
            tint: themePalette.elevated
            frosted: false
        }

        anchors.horizontalCenter: root.vertical ? undefined : dock.horizontalCenter
        anchors.right: root.vertical ? dock.right : undefined
        anchors.bottom: root.vertical ? dock.verticalCenter : dock.top
        anchors.top: root.vertical ? undefined
                    : root.edge === "top" ? dock.bottom : undefined
        anchors.margins: 10

        ScrollView {
            anchors.fill: parent
            anchors.margins: 12
            contentWidth: availableWidth
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

            Column {
                id: popupColumn
                width: parent.width
                spacing: 5

                Text {
                    width: parent.width
                    text: root.popupTitle
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    leftPadding: 4
                    topPadding: 4
                    bottomPadding: 4
                }

                Repeater {
                    model: root.popupItems

                    Rectangle {
                        required property var modelData
                        required property int index
                        width: popupColumn.width
                        height: themePalette.original ? 42 : 24 + themePalette.metrics.rowPadding
                        radius: themePalette.original ? 12 : themePalette.metrics.small
                        color: popupMouse.containsMouse
                               ? themePalette.surfaceHover : "transparent"

                        Row {
                            anchors.left: parent.left
                            anchors.leftMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 8

                            Image {
                                anchors.verticalCenter: parent.verticalCenter
                                visible: (modelData.icon || "").length > 0
                                source: (modelData.icon || "").length > 0
                                        ? qmlIcons.url(modelData.icon,
                                                       themePalette.text, 22) : ""
                                sourceSize.width: 22
                                sourceSize.height: 22
                            }

                            Text {
                                anchors.verticalCenter: parent.verticalCenter
                                text: (modelData.prefix || "") + modelData.label
                                color: themePalette.text
                                font.pixelSize: 14
                            }
                        }

                        MouseArea {
                            id: popupMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.popupEntryClicked(index)
                        }
                    }
                }
            }
        }
    }
}
