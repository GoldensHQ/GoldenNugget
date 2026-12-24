// Apply / Restore action cards.
// Context: applyController (src/gui/ios/apply.py), texts, themePalette.

import QtQuick
import QtQuick.Controls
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

        // ----- Apply -----
        Text {
            Layout.fillWidth: true
            visible: applyController.actionsVisible
            text: texts.applySection
            color: themePalette.muted
            font.pixelSize: 12
            font.letterSpacing: 0.7
            font.capitalization: Font.AllUppercase
            font.weight: Font.DemiBold
        }

        Rectangle {
            Layout.fillWidth: true
            visible: applyController.actionsVisible
            implicitHeight: applyColumn.implicitHeight + 24
            radius: themePalette.original ? 16 : themePalette.metrics.card
            color: themePalette.card
            border.width: 1
            border.color: themePalette.border

            ColumnLayout {
                id: applyColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                anchors.topMargin: 12
                spacing: 10

                Text {
                    Layout.fillWidth: true
                    text: texts.applyDescription
                    color: themePalette.muted
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                }

                ActionSurface {
                    id: applyButton
                    Layout.fillWidth: true
                    Layout.preferredHeight: 48
                    originalRadius: 14
                    enabled: !applyController.busy && applyController.connected
                    opacity: enabled ? 1.0 : 0.45
                    color: enabled
                           ? (applyHover.containsMouse
                              ? themePalette.accentHover : themePalette.accent)
                           : themePalette.chip

                    Text {
                        anchors.centerIn: parent
                        text: texts.applyButton
                        color: applyButton.enabled
                               ? themePalette.onAccent : themePalette.muted
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }

                    MouseArea {
                        id: applyHover
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: applyButton.enabled
                        cursorShape: enabled
                                     ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: applyController.applyTweaks()
                    }

                    ToolTip.visible: applyHover.containsMouse && applyButton.enabled
                    ToolTip.text: texts.applyTooltip
                }

                ActionSurface {
                    id: previewButton
                    Layout.fillWidth: true
                    Layout.preferredHeight: 44
                    originalRadius: 12
                    color: previewHover.containsMouse
                           ? themePalette.surfaceHover : themePalette.elevated
                    border.width: 1
                    border.color: themePalette.border

                    Text {
                        anchors.centerIn: parent
                        text: texts.previewButton
                        color: themePalette.text
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                    }

                    MouseArea {
                        id: previewHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: applyController.previewDevice()
                    }

                    ToolTip.visible: previewHover.containsMouse
                    ToolTip.text: texts.previewTooltip
                }
            }
        }

        // ----- Restore -----
        Text {
            Layout.fillWidth: true
            Layout.topMargin: 4
            visible: applyController.actionsVisible
            text: texts.restoreSection
            color: themePalette.muted
            font.pixelSize: 12
            font.letterSpacing: 0.7
            font.capitalization: Font.AllUppercase
            font.weight: Font.DemiBold
        }

        Rectangle {
            Layout.fillWidth: true
            visible: applyController.actionsVisible
            implicitHeight: restoreColumn.implicitHeight + 24
            radius: themePalette.original ? 16 : themePalette.metrics.card
            color: themePalette.card
            border.width: 1
            border.color: themePalette.border

            ColumnLayout {
                id: restoreColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                anchors.topMargin: 12
                spacing: 10

                Text {
                    Layout.fillWidth: true
                    text: texts.restoreDescription
                    color: themePalette.muted
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                }

                ActionSurface {
                    id: restoreButton
                    Layout.fillWidth: true
                    Layout.preferredHeight: 48
                    originalRadius: 14
                    enabled: !applyController.busy && applyController.connected
                    opacity: enabled ? 1.0 : 0.45
                    color: enabled
                           ? (restoreHover.containsMouse
                              ? Qt.darker(themePalette.error, 1.12)
                              : themePalette.error)
                           : themePalette.chip

                    Text {
                        anchors.centerIn: parent
                        text: texts.restoreButton
                        color: restoreButton.enabled
                               ? themePalette.onAccent : themePalette.muted
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                    }

                    MouseArea {
                        id: restoreHover
                        anchors.fill: parent
                        hoverEnabled: true
                        enabled: restoreButton.enabled
                        cursorShape: enabled
                                     ? Qt.PointingHandCursor : Qt.ArrowCursor
                        onClicked: applyController.restoreDefaults()
                    }

                    ToolTip.visible: restoreHover.containsMouse && restoreButton.enabled
                    ToolTip.text: texts.restoreTooltip
                }
            }
        }

        // ----- Pause photo transfer (only while a media restore runs) -----
        ActionSurface {
            Layout.fillWidth: true
            visible: applyController.pauseVisible
            Layout.preferredHeight: 44
            originalRadius: 12
            enabled: applyController.pauseEnabled
            opacity: enabled ? 1.0 : 0.6
            color: pauseHover.containsMouse && enabled
                   ? themePalette.surfaceHover : themePalette.elevated
            border.width: 1
            border.color: themePalette.border

            Text {
                anchors.centerIn: parent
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
