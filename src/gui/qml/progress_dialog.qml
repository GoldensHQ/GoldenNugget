// Indeterminate progress dialog for the backup-cache refresh.
// progressController comes from src/gui/main_window_mixins.py.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 28
        spacing: 16

        Text {
            Layout.fillWidth: true
            text: progressController.title
            color: themePalette.text
            font.pixelSize: 19
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            Layout.fillHeight: true
            text: progressController.label
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            verticalAlignment: Text.AlignTop
        }

        Rectangle {
            id: track
            Layout.fillWidth: true
            Layout.preferredHeight: 6
            radius: 3
            color: themePalette.border
            clip: true

            Rectangle {
                id: pill
                width: track.width * 0.3
                height: track.height
                radius: 3
                color: themePalette.accent

                NumberAnimation on x {
                    from: -pill.width
                    to: track.width
                    duration: 1200
                    loops: Animation.Infinite
                    running: !progressController.reduceMotion
                }
            }
        }
    }
}
