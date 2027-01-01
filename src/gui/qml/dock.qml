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
    property string moreLabel: ""
    property string settingsLabel: ""
    property string deviceLabel: "Connect device"
    property string deviceIcon: ""
    property bool deviceConnected: false
    property bool reduceMotion: false

    // A single pathologically long translation is elided at this width; the
    // whole row is additionally scaled to fit narrow windows (see dockRow).
    readonly property real labelMaxWidth: 160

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
        radius: 14
        color: entryMouse.containsMouse
               ? themePalette.surfaceHover
               : modelData.selected ? themePalette.chip : "transparent"
        scale: entryMouse.pressed ? 0.94 : entryMouse.containsMouse ? 1.03 : 1.0

        Behavior on color {
            ColorAnimation { duration: root.reduceMotion ? 0 : 140 }
        }
        Behavior on scale {
            NumberAnimation {
                duration: root.reduceMotion ? 0 : 120
                easing.type: Easing.OutCubic
            }
        }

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
                width: Math.min(implicitWidth, root.labelMaxWidth)
                text: entry.modelData.label
                color: themePalette.text
                font.pixelSize: 13
                font.weight: modelData.selected ? Font.DemiBold : Font.Medium
                elide: Text.ElideRight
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
        radius: 14
        color: utilityMouse.containsMouse ? themePalette.surfaceHover : "transparent"
        scale: utilityMouse.pressed ? 0.94 : utilityMouse.containsMouse ? 1.03 : 1.0

        Behavior on color {
            ColorAnimation { duration: root.reduceMotion ? 0 : 140 }
        }
        Behavior on scale {
            NumberAnimation {
                duration: root.reduceMotion ? 0 : 120
                easing.type: Easing.OutCubic
            }
        }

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
                width: Math.min(implicitWidth, root.labelMaxWidth)
                text: utility.label
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.Medium
                elide: Text.ElideRight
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
        radius: 14
        color: deviceMouse.containsMouse
               ? themePalette.surfaceHover : "transparent"
        scale: deviceMouse.pressed ? 0.94 : deviceMouse.containsMouse ? 1.03 : 1.0

        Behavior on color {
            ColorAnimation { duration: root.reduceMotion ? 0 : 140 }
        }
        Behavior on scale {
            NumberAnimation {
                duration: root.reduceMotion ? 0 : 120
                easing.type: Easing.OutCubic
            }
        }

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
                width: Math.min(implicitWidth,
                                Math.max(44, root.labelMaxWidth - 16))
                elide: Text.ElideRight
            }

            // Connected indicator: a quiet dot, not another label.
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: 7
                height: 7
                radius: 3.5
                color: themePalette.success
                opacity: root.deviceConnected ? 1 : 0
                visible: opacity > 0
                scale: root.deviceConnected ? 1 : 0.4

                Behavior on opacity {
                    NumberAnimation { duration: root.reduceMotion ? 0 : 160 }
                }
                Behavior on scale {
                    NumberAnimation {
                        duration: root.reduceMotion ? 0 : 180
                        easing.type: Easing.OutBack
                    }
                }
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
        objectName: "dockPanel"
        width: root.vertical ? 64
               : Math.min(root.width - 24, dockRow.implicitWidth + 16)
        height: root.vertical ? dockColumn.implicitHeight + 16 : 56
        radius: 24
        color: "transparent"

        // Shrink the whole entry row uniformly when translated labels make it
        // wider than the window, instead of letting labels spill past the pill.
        readonly property real rowFitScale: root.vertical ? 1
            : Math.min(1, (width - 16) / Math.max(1, dockRow.implicitWidth))

        Behavior on width {
            NumberAnimation {
                duration: root.reduceMotion ? 0 : 180
                easing.type: Easing.OutCubic
            }
        }
        Behavior on height {
            NumberAnimation {
                duration: root.reduceMotion ? 0 : 180
                easing.type: Easing.OutCubic
            }
        }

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
        anchors.left: root.vertical && root.edge !== "right"
                      ? parent.left : undefined
        anchors.right: root.vertical && root.edge === "right"
                       ? parent.right : undefined
        anchors.margins: 12

        Row {
            id: dockRow
            visible: !root.vertical
            anchors.centerIn: parent
            spacing: 3
            scale: dock.rowFitScale

            DeviceEntry { }

            Repeater {
                model: root.items
                delegate: DockEntry { }
            }

            UtilityEntry {
                id: horizontalMore
                objectName: "moreDockEntry"
                label: root.moreLabel
                iconPath: ":/icon/globe.svg"
                onActivated: root.moreRequested()
            }

            UtilityEntry {
                label: root.settingsLabel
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
                id: verticalMore
                objectName: "moreDockEntry"
                label: root.moreLabel
                iconPath: ":/icon/globe.svg"
                onActivated: root.moreRequested()
            }

            UtilityEntry {
                label: root.settingsLabel
                iconPath: ":/icon/gear.svg"
                onActivated: root.settingsRequested()
            }
        }
    }

    // The popup hangs off the More button (not the dock's centre) so it reads
    // as a menu for that entry. The horizontal row may be scale-to-fit, so the
    // entry's centre is mapped through that scale about the dock's centre.
    readonly property Item moreEntry: root.vertical ? verticalMore : horizontalMore
    readonly property Item moreContainer: root.vertical ? dockColumn : dockRow
    readonly property real moreScale: root.vertical ? 1 : dock.rowFitScale
    readonly property real moreCenterX:
        dock.x + dock.width / 2
        + (moreEntry.x + moreEntry.width / 2 - moreContainer.width / 2) * moreScale
    readonly property real moreCenterY:
        dock.y + dock.height / 2
        + (moreEntry.y + moreEntry.height / 2 - moreContainer.height / 2) * moreScale
    readonly property real moreLeft: moreCenterX - moreEntry.width * moreScale / 2
    readonly property real moreRight: moreCenterX + moreEntry.width * moreScale / 2
    readonly property real moreBottom: moreCenterY + moreEntry.height * moreScale / 2
    readonly property bool popupOnLeft: root.vertical
                          && dock.x + dock.width / 2 > root.width / 2

    Rectangle {
        id: popup
        objectName: "dockPopup"
        visible: root.popupVisible || opacity > 0
        enabled: root.popupVisible
        width: Math.min(300, Math.max(160, root.width - 24))
        height: Math.min(520, popupColumn.implicitHeight + 24)
        color: "transparent"
        opacity: root.popupVisible ? 1 : 0
        scale: root.popupVisible ? 1 : 0.92
        transformOrigin: root.vertical
                         ? (root.popupOnLeft ? Item.BottomRight : Item.BottomLeft)
                         : (root.edge === "top" ? Item.TopRight : Item.BottomRight)

        x: {
            if (root.vertical) {
                const rawX = root.popupOnLeft
                        ? dock.x - popup.width - 10
                        : dock.x + dock.width + 10
                return Math.max(12, Math.min(root.width - popup.width - 12, rawX))
            }
            return Math.max(12, Math.min(root.width - popup.width - 12,
                                         root.moreRight - popup.width))
        }
        y: {
            if (root.vertical) {
                const rawY = root.moreBottom - popup.height
                return Math.max(12, Math.min(root.height - popup.height - 12, rawY))
            }
            const rawY = root.edge === "top"
                    ? dock.y + dock.height + 10
                    : dock.y - popup.height - 10
            return Math.max(12, Math.min(root.height - popup.height - 12, rawY))
        }

        Behavior on opacity {
            NumberAnimation { duration: root.reduceMotion ? 0 : 150 }
        }
        Behavior on scale {
            NumberAnimation {
                duration: root.reduceMotion ? 0 : 190
                easing.type: Easing.OutCubic
            }
        }
        Behavior on height {
            NumberAnimation {
                duration: root.reduceMotion ? 0 : 180
                easing.type: Easing.OutCubic
            }
        }

        GlassSurface {
            anchors.fill: parent
            radius: 20
            source: root.backdrop
            tint: themePalette.elevated
            frosted: false
        }

        ScrollView {
            id: popupScroll
            anchors.fill: parent
            anchors.margins: 12
            contentWidth: availableWidth
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical: AppScrollBar {
                parent: popupScroll
                x: popupScroll.width - width
                y: popupScroll.topPadding
                height: popupScroll.availableHeight
            }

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
                    wrapMode: Text.WordWrap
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
                        height: 42
                        radius: 12
                        color: popupMouse.containsMouse
                               ? themePalette.surfaceHover : "transparent"

                        Behavior on color {
                            ColorAnimation {
                                duration: root.reduceMotion ? 0 : 120
                            }
                        }

                        Row {
                            id: popupEntryRow
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 8

                            Image {
                                id: popupEntryIcon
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
                                width: Math.max(0, popupEntryRow.width
                                               - (popupEntryIcon.visible ? 30 : 0))
                                text: (modelData.prefix || "") + modelData.label
                                color: themePalette.text
                                font.pixelSize: 14
                                elide: Text.ElideRight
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
