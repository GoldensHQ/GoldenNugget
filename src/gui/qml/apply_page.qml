// Apply page: the pause control for an in-flight photo transfer.
// Context: applyController (src/gui/ios/apply.py), themePalette.

import QtQuick
import QtQuick.Layouts

Item {
    id: root

    // Height of the drawn content; the host pins itself to it so the
    // progress / Find My / result cards can follow in the same scroll area.
    property int contentHeight: column.implicitHeight

    ColumnLayout {
        id: column
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        spacing: 8

        // ----- Pause photo transfer (only while a media restore runs) -----
        Rectangle {
            Layout.fillWidth: true
            visible: applyController.pauseVisible
            Layout.preferredHeight: 44
            radius: 12
            enabled: applyController.pauseEnabled
            opacity: enabled ? 1.0 : 0.6
            color: pauseHover.containsMouse && enabled
                   ? themePalette.surfaceHover : themePalette.elevated
            border.width: 1
            border.color: themePalette.border

            Text {
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: applyController.pauseText
                color: themePalette.text
                font.pixelSize: 14
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: pauseHover
                anchors.fill: parent
                hoverEnabled: true
                enabled: parent.enabled
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: applyController.togglePause()
            }
        }
    }
}
