// Floating device pill over the bottom dock (the "Device" dock entry).
// experienceController comes from src/gui/experience.py.

import QtQuick

Item {
    id: root

    // Glass frame behind the pill (the old DeviceDockFrame paint).
    Rectangle {
        anchors.fill: parent
        radius: 24
        color: Qt.rgba(1, 1, 1, 0.045)
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 0.09)
    }

    Rectangle {
        id: pill
        anchors.fill: parent
        anchors.margins: 2
        radius: 22
        color: area.containsMouse ? themePalette.surfaceHover : themePalette.card
        border.width: 1
        border.color: themePalette.border

        Row {
            anchors.centerIn: parent
            spacing: 8

            Image {
                anchors.verticalCenter: parent.verticalCenter
                source: qmlIcons.url(experienceController.deviceIconPath,
                                     themePalette.muted, 19)
                sourceSize.width: 19
                sourceSize.height: 19
                fillMode: Image.PreserveAspectFit
            }

            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: experienceController.deviceLabel
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
        }
    }

    MouseArea {
        id: area
        anchors.fill: pill
        hoverEnabled: true
        cursorShape: Qt.PointingHandCursor
        onClicked: experienceController.deviceClicked()
        onContainsMouseChanged: experienceController.deviceHovered(containsMouse)
    }
}
