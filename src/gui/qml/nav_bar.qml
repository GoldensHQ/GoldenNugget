// Shared page header (the QML port of the old LiquidNavBar).
// Context: navBarController, themePalette, qmlIcons.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    property int topMargin: 8
    property int leadingInset: 0
    property int trailingInset: 0
    property bool backVisible: true
    property string backText: "Back"
    property string title: ""
    property string iconPath: ""
    property var categories: []
    property var rightActions: []
    property int selectedCategory: -1

    signal backClicked()
    signal categoryClicked(int index)
    signal rightActionClicked(int index)

    implicitHeight: (categories.length > 1 ? 84 : 50) + topMargin

    onCategoriesChanged: categoryFlick.contentX = 0

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: themePalette.divider
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 14
        anchors.rightMargin: 14
        anchors.topMargin: root.topMargin
        anchors.bottomMargin: 4
        spacing: 2

        RowLayout {
            id: topRow
            Layout.fillWidth: true
            Layout.leftMargin: root.leadingInset
            Layout.rightMargin: root.trailingInset
            spacing: 12

            // Long translated titles must elide inside the heading capsule
            // instead of pushing the right-hand actions off the window. The
            // budget is computed from the row width and the natural width of
            // the actions, so the binding never depends on the laid-out title
            // width (which would be a loop).
            readonly property real headingChrome:
                24 + 4
                + (root.backVisible ? backCapsule.width + 8 + 1 + 8 : 0)
                + (root.iconPath.length > 0 ? 30 + 8 : 0)
            readonly property real titleBudget: Math.max(
                72,
                topRow.width - 24 - actionsRow.implicitWidth
                - topRow.headingChrome)

            Rectangle {
                id: heading
                Layout.alignment: Qt.AlignVCenter
                implicitHeight: 40
                implicitWidth: headingRow.implicitWidth + 24
                radius: 18
                color: themePalette.card
                border.width: 1
                border.color: themePalette.divider

                Row {
                    id: headingRow
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.left: parent.left
                    anchors.leftMargin: 4
                    spacing: 8

                    Rectangle {
                        id: backCapsule
                        visible: root.backVisible
                        height: 32
                        width: backRow.implicitWidth + 32
                        anchors.verticalCenter: parent.verticalCenter
                        radius: 16
                        color: backMouse.containsMouse
                               ? themePalette.surfaceHover : "transparent"

                        Row {
                            id: backRow
                            anchors.centerIn: parent
                            spacing: 6

                            Image {
                                anchors.verticalCenter: parent.verticalCenter
                                source: qmlIcons.url(":/icon/chevron.left.svg",
                                                     themePalette.text, 12)
                                sourceSize.width: 12
                                sourceSize.height: 12
                            }

                            Text {
                                text: root.backText
                                color: themePalette.text
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                            }
                        }

                        MouseArea {
                            id: backMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.backClicked()
                        }
                    }

                    Rectangle {
                        visible: root.backVisible
                        width: 1
                        height: 22
                        anchors.verticalCenter: parent.verticalCenter
                        color: themePalette.divider
                    }

                    Image {
                        anchors.verticalCenter: parent.verticalCenter
                        visible: root.iconPath.length > 0
                        source: root.iconPath.length > 0
                                ? qmlIcons.url(root.iconPath, themePalette.text, 30) : ""
                        sourceSize.width: 30
                        sourceSize.height: 30
                    }

                    Text {
                        id: pageTitle
                        anchors.verticalCenter: parent.verticalCenter
                        width: Math.min(implicitWidth, topRow.titleBudget)
                        text: root.title
                        color: themePalette.text
                        font.pixelSize: 27
                        font.weight: Font.DemiBold
                        elide: Text.ElideRight
                    }
                }
            }

            Item { Layout.fillWidth: true }

            RowLayout {
                id: actionsRow
                spacing: 4

                Repeater {
                    model: root.rightActions

                    Rectangle {
                        implicitHeight: 36
                        implicitWidth: Math.min(220, actionLabel.implicitWidth + 28)
                        Layout.maximumWidth: 220
                        radius: 10
                        color: actionMouse.containsMouse
                               ? themePalette.surfaceHover : "transparent"

                        Text {
                            id: actionLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: modelData.text
                            color: modelData.danger
                                   ? themePalette.error : themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }

                        MouseArea {
                            id: actionMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.rightActionClicked(index)
                        }
                    }
                }
            }
        }

        Flickable {
            id: categoryFlick
            visible: root.categories.length > 1
            Layout.fillWidth: true
            Layout.preferredHeight: 32
            contentWidth: categoryRow.width
            contentHeight: 32
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            // Vertical wheel scrolls the pill row sideways; horizontal wheel
            // and trackpad pans use their own delta.
            WheelHandler {
                // Accept synthesized wheel events (Wayland and macOS trackpads)
                // in addition to discrete mouse wheel events.
                acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad

                onWheel: (event) => {
                    const pixel = event.pixelDelta
                    const angle = event.angleDelta
                    const delta = (pixel.x !== 0 || pixel.y !== 0
                                   ? (pixel.x !== 0 ? pixel.x : pixel.y)
                                   : (angle.x !== 0 ? angle.x : angle.y)) * 2
                    const limit = Math.max(0, categoryFlick.contentWidth
                                              - categoryFlick.width)
                    const target = Math.max(0, Math.min(limit,
                                             categoryFlick.contentX - delta))
                    categoryFlick.contentX = target
                    event.accepted = true
                }
            }

            Row {
                id: categoryRow
                spacing: 4

                Repeater {
                    model: root.categories

                    Rectangle {
                        height: 32
                        width: categoryLabel.implicitWidth + 24
                        radius: 16
                        readonly property bool selected:
                            index === root.selectedCategory
                        color: selected
                               ? themePalette.accent
                               : categoryMouse.containsMouse
                                 ? themePalette.surfaceHover : "transparent"

                        Text {
                            id: categoryLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: modelData.label
                            color: selected ? themePalette.onAccent
                                            : themePalette.text
                            font.pixelSize: 12
                            font.weight: Font.DemiBold
                        }

                        MouseArea {
                            id: categoryMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.categoryClicked(index)
                        }
                    }
                }
            }
        }
    }
}
