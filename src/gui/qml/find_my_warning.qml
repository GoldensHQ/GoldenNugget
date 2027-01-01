// Inline, cancellable Find My wait for the active restore worker.
// findMyController comes from src/gui/ios/find_my_warning.py.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    radius: 16
    color: themePalette.card
    border.width: 1
    border.color: themePalette.warning
    implicitHeight: row.implicitHeight + 28

    RowLayout {
        id: row
        anchors.fill: parent
        anchors.margins: 14
        spacing: 12

        Image {
            Layout.alignment: Qt.AlignTop
            source: qmlIcons.url(":/icon/find-my.svg", themePalette.warning, 30)
            sourceSize.width: 30
            sourceSize.height: 30
            Layout.preferredWidth: 30
            Layout.preferredHeight: 30
            fillMode: Image.PreserveAspectFit
        }

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 5

            Text {
                Layout.fillWidth: true
                text: findMyController.title
                color: themePalette.warning
                font.pixelSize: 16
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }

            Text {
                Layout.fillWidth: true
                text: findMyController.description
                color: themePalette.text
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            Text {
                Layout.fillWidth: true
                text: findMyController.checkStatus
                color: themePalette.muted
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }

        Rectangle {
            id: cancelButton
            Layout.alignment: Qt.AlignVCenter
            Layout.preferredWidth: cancelLabel.implicitWidth + 28
            Layout.preferredHeight: 40
            radius: 12
            color: cancelArea.containsMouse && findMyController.cancelEnabled
                   ? themePalette.surfaceHover : themePalette.elevated
            border.width: 1
            border.color: themePalette.border
            opacity: findMyController.cancelEnabled ? 1.0 : 0.6

            Text {
                id: cancelLabel
                anchors.centerIn: parent
                width: Math.max(0, parent.width - 16)
                horizontalAlignment: Text.AlignHCenter
                elide: Text.ElideRight
                text: findMyController.cancelText
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }

            MouseArea {
                id: cancelArea
                anchors.fill: parent
                hoverEnabled: true
                enabled: findMyController.cancelEnabled
                cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                onClicked: findMyController.cancel()
            }
        }
    }
}
