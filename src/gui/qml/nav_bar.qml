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
    property string title: ""
    property string iconPath: ""
    property var categories: []
    property var rightActions: []
    property int selectedCategory: -1

    signal backClicked()
    signal categoryClicked(int index)
    signal rightActionClicked(int index)

    implicitHeight: (categories.length > 1 ? 84 : 50) + topMargin

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        color: themePalette.divider
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 14 + root.leadingInset
        anchors.rightMargin: 14 + root.trailingInset
        anchors.topMargin: root.topMargin
        anchors.bottomMargin: 4
        spacing: 2

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Rectangle {
                id: heading
                Layout.alignment: Qt.AlignVCenter
                implicitHeight: 40
                implicitWidth: headingRow.implicitWidth + 24
                radius: themePalette.original ? 18 : themePalette.metrics.card
                color: themePalette.original ? themePalette.card : "transparent"
                border.width: themePalette.original ? 1 : 0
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
                        radius: themePalette.original ? 16 : themePalette.metrics.button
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
                                text: "Back"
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
                        anchors.verticalCenter: parent.verticalCenter
                        text: root.title
                        color: themePalette.text
                        font.pixelSize: themePalette.metrics.titleSize
                        font.weight: Font.DemiBold
                    }
                }
            }

            Item { Layout.fillWidth: true }

            RowLayout {
                spacing: 4

                Repeater {
                    model: root.rightActions

                    Rectangle {
                        implicitHeight: 36
                        implicitWidth: actionLabel.implicitWidth + 28
                        radius: themePalette.original ? 10 : themePalette.metrics.small
                        color: actionMouse.containsMouse
                               ? themePalette.surfaceHover : "transparent"

                        Text {
                            id: actionLabel
                            anchors.centerIn: parent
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
            visible: root.categories.length > 1
            Layout.fillWidth: true
            Layout.preferredHeight: 32
            contentWidth: categoryRow.width
            contentHeight: 32
            clip: true
            boundsBehavior: Flickable.StopAtBounds

            Row {
                id: categoryRow
                spacing: 4

                Repeater {
                    model: root.categories

                    Rectangle {
                        height: 32
                        width: categoryLabel.implicitWidth + 24
                        radius: themePalette.original ? 16 : themePalette.metrics.button
                        color: index === root.selectedCategory
                               ? themePalette.card
                               : categoryMouse.containsMouse
                                 ? themePalette.surfaceHover : "transparent"

                        SelectionMark { selected: index === root.selectedCategory }
                        Text {
                            id: categoryLabel
                            anchors.centerIn: parent
                            text: modelData.label
                            color: themePalette.text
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
