// Pre-apply summary: what the action will do, with confirm/cancel.
// summaryController comes from src/gui/ios/components.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 24
        anchors.rightMargin: 24
        anchors.topMargin: 20
        anchors.bottomMargin: 20
        spacing: 12

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Image {
                source: qmlIcons.url(":/icon/toggles.svg", themePalette.text, 36)
                sourceSize.width: 36
                sourceSize.height: 36
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                fillMode: Image.PreserveAspectFit
            }

            Text {
                Layout.fillWidth: true
                text: summaryController.title
                color: themePalette.text
                font.pixelSize: 20
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }
        }

        ScrollView {
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 140
            Layout.maximumHeight: 320
            clip: true
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            Rectangle {
                width: parent.width
                implicitHeight: rows.implicitHeight + 32
                radius: themePalette.original ? 16 : themePalette.metrics.card
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                ColumnLayout {
                    id: rows
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 16
                    spacing: 12

                    Repeater {
                        model: summaryController.lines
                        delegate: Text {
                            required property string modelData
                            Layout.fillWidth: true
                            text: modelData
                            color: themePalette.text
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }

        Text {
            visible: summaryController.muted.length > 0
            Layout.fillWidth: true
            text: summaryController.muted
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12
            visible: summaryController.hasDetails || summaryController.hasPreview

            ActionSurface {
                visible: summaryController.hasDetails
                Layout.preferredWidth: detailsLabel.implicitWidth + 28
                Layout.preferredHeight: 40
                originalRadius: 12
                color: detailsArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: detailsLabel
                    anchors.centerIn: parent
                    text: summaryController.detailsText
                    color: themePalette.text
                    font.pixelSize: 13
                }
                MouseArea {
                    id: detailsArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: summaryController.showDetails()
                }
            }

            ActionSurface {
                visible: summaryController.hasPreview
                Layout.preferredWidth: previewLabel.implicitWidth + 28
                Layout.preferredHeight: 40
                originalRadius: 12
                color: previewArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: previewLabel
                    anchors.centerIn: parent
                    text: summaryController.previewText
                    color: themePalette.text
                    font.pixelSize: 13
                }
                MouseArea {
                    id: previewArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: summaryController.showPreview()
                }
            }

            Item { Layout.fillWidth: true }
        }

        CheckBox {
            visible: summaryController.acknowledgeText.length > 0
            Layout.fillWidth: true
            text: summaryController.acknowledgeText
            palette.windowText: themePalette.text
            palette.text: themePalette.text
            onToggled: summaryController.setAcknowledged(checked)
            contentItem: Text {
                text: parent.text
                color: themePalette.text
                font.pixelSize: 13
                wrapMode: Text.WordWrap
                leftPadding: 28
            }
            indicator: Rectangle {
                x: 2
                anchors.verticalCenter: parent.verticalCenter
                width: 18
                height: 18
                radius: 4
                color: parent.checked ? themePalette.accent : "transparent"
                border.width: 1
                border.color: parent.checked ? themePalette.accent : themePalette.border
                Text {
                    anchors.centerIn: parent
                    visible: parent.parent.checked
                    text: "✓"
                    color: themePalette.onAccent
                    font.pixelSize: 12
                    font.weight: Font.Bold
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                visible: summaryController.extraText.length > 0
                Layout.preferredWidth: extraLabel.implicitWidth + 28
                Layout.preferredHeight: 48
                originalRadius: 14
                color: extraArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: extraLabel
                    anchors.centerIn: parent
                    text: summaryController.extraText
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: extraArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: summaryController.chooseExtra()
                }
            }

            Item { Layout.fillWidth: true }

            ActionSurface {
                Layout.preferredWidth: cancelLabel.implicitWidth + 36
                Layout.preferredHeight: 48
                originalRadius: 14
                color: cancelArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.elevated
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: cancelLabel
                    anchors.centerIn: parent
                    text: summaryController.cancelText
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: summaryController.cancel()
                }
            }

            ActionSurface {
                Layout.preferredWidth: confirmLabel.implicitWidth + 36
                Layout.preferredHeight: 48
                originalRadius: 14
                opacity: summaryController.confirmEnabled ? 1.0 : 0.45
                color: summaryController.confirmEnabled
                       && confirmArea.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: confirmLabel
                    anchors.centerIn: parent
                    text: summaryController.confirmText
                    color: themePalette.onAccent
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: confirmArea
                    anchors.fill: parent
                    enabled: summaryController.confirmEnabled
                    hoverEnabled: true
                    cursorShape: enabled ? Qt.PointingHandCursor : Qt.ArrowCursor
                    onClicked: summaryController.confirm()
                }
            }
        }
    }

    Keys.onReturnPressed: summaryController.confirm()
    Keys.onEscapePressed: summaryController.cancel()
    Component.onCompleted: forceActiveFocus()
}
