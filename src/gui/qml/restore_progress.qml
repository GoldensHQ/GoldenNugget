// Persistent restore progress driven by device-operation stage notifications.
// restoreController comes from src/gui/ios/restore_progress.py.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    radius: 16
    color: themePalette.card
    border.width: 1
    border.color: themePalette.border
    readonly property int verticalPadding:
        restoreController.state.compact ? 14 : 18
    implicitHeight: content.implicitHeight + verticalPadding * 2

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: restoreController.state.compact ? 16 : 20
        anchors.rightMargin: restoreController.state.compact ? 16 : 20
        anchors.topMargin: root.verticalPadding
        spacing: restoreController.state.compact ? 10 : 16

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Item {
                Layout.alignment: Qt.AlignTop
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36

                Image {
                    anchors.fill: parent
                    source: restoreController.state.statusIconArtwork
                            ? restoreController.state.statusIconPath
                            : qmlIcons.url(restoreController.state.statusIconPath,
                                           restoreController.state.statusIconColor, 32)
                    sourceSize.width: 32
                    sourceSize.height: 32
                    fillMode: Image.PreserveAspectFit
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6

                Text {
                    Layout.fillWidth: true
                    text: restoreController.state.phase
                    color: themePalette.text
                    font.pixelSize: restoreController.state.compact ? 15 : 17
                    font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap
                }

                Text {
                    Layout.fillWidth: true
                    text: restoreController.state.status
                    color: themePalette.muted
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            visible: restoreController.state.afcVisible

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 8
                radius: 4
                color: themePalette.border
                clip: true

                Rectangle {
                    id: afcPill
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: restoreController.state.afcProgress < 0
                           ? parent.width * 0.34 : parent.width * restoreController.state.afcProgress / 100
                    x: {
                        if (restoreController.state.afcProgress >= 0)
                            return 0
                        const p = 1.0 - Math.abs(2.0 * restoreController.state.afcPulseValue - 1.0)
                        const eased = p * p * (3.0 - 2.0 * p)
                        return (parent.width - width) * eased
                    }
                    radius: 4
                    color: themePalette.error
                }
            }

            Text {
                Layout.preferredWidth: 64
                horizontalAlignment: Text.AlignRight
                text: restoreController.state.afcPercentText
                color: themePalette.text
                font.pixelSize: restoreController.state.compact ? 17 : 15
                font.weight: Font.DemiBold
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            visible: !restoreController.state.compact

            Repeater {
                model: restoreController.state.steps
                delegate: Rectangle {
                    id: step
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    implicitHeight: stepColumn.implicitHeight + 20
                    radius: 12
                    color: modelData.state === "active"
                           ? themePalette.chip
                           : modelData.state === "skipped"
                             ? "transparent" : themePalette.elevated
                    border.width: modelData.state === "active" ? 1 : 0
                    border.color: themePalette.accent
                    opacity: modelData.state === "pending" ? 0.62 : 1.0

                    ColumnLayout {
                        id: stepColumn
                        anchors.centerIn: parent
                        width: parent.width - 16
                        spacing: 6

                        Image {
                            Layout.alignment: Qt.AlignHCenter
                            source: qmlIcons.url(step.modelData.iconPath,
                                                 step.modelData.color, 24)
                            sourceSize.width: 24
                            sourceSize.height: 24
                            Layout.preferredWidth: 24
                            Layout.preferredHeight: 24
                            fillMode: Image.PreserveAspectFit
                        }

                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: step.modelData.title
                            color: step.modelData.state === "active"
                                   ? themePalette.text : themePalette.muted
                            font.pixelSize: 11
                            font.weight: step.modelData.state === "active"
                                          ? Font.DemiBold : Font.Normal
                            wrapMode: Text.WordWrap
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Rectangle {
                Layout.fillWidth: true
                Layout.preferredHeight: 8
                radius: 4
                color: themePalette.border
                clip: true

                Rectangle {
                    id: pill
                    anchors.top: parent.top
                    anchors.bottom: parent.bottom
                    width: restoreController.state.progress < 0
                           ? parent.width * 0.34 : parent.width * restoreController.state.progress / 100
                    x: {
                        if (restoreController.state.progress >= 0)
                            return 0
                        const p = 1.0 - Math.abs(2.0 * restoreController.state.phaseValue - 1.0)
                        const eased = p * p * (3.0 - 2.0 * p)
                        return (parent.width - width) * eased
                    }
                    radius: 4
                    color: themePalette.accent
                }
            }

            Text {
                Layout.preferredWidth: 64
                horizontalAlignment: Text.AlignRight
                text: restoreController.state.percentText
                color: themePalette.text
                font.pixelSize: restoreController.state.compact ? 17 : 15
                font.weight: Font.DemiBold
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8
            visible: restoreController.state.timeVisible

            Image {
                source: qmlIcons.url(":/icon/clock.svg", themePalette.accent, 22)
                sourceSize.width: 22
                sourceSize.height: 22
                Layout.preferredWidth: 22
                Layout.preferredHeight: 22
                fillMode: Image.PreserveAspectFit
            }

            Text {
                Layout.fillWidth: true
                text: restoreController.state.eta
                color: themePalette.muted
                font.pixelSize: 13
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }
        }

        Rectangle {
            Layout.fillWidth: true
            implicitHeight: warningRow.implicitHeight + 28
            radius: 14
            color: themePalette.chip
            visible: !restoreController.state.compact

            RowLayout {
                id: warningRow
                anchors.fill: parent
                anchors.margins: 14
                spacing: 12

                Image {
                    Layout.alignment: Qt.AlignVCenter
                    source: qmlIcons.url(":/icon/restore-warning.svg",
                                         themePalette.warning, 28)
                    sourceSize.width: 32
                    sourceSize.height: 32
                    Layout.preferredWidth: 32
                    Layout.preferredHeight: 32
                    fillMode: Image.PreserveAspectFit
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 3

                    Text {
                        Layout.fillWidth: true
                        text: restoreController.state.warningTitle
                        color: themePalette.warning
                        font.pixelSize: 14
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                    }

                    Text {
                        Layout.fillWidth: true
                        text: restoreController.state.warningDetail
                        color: themePalette.muted
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
}
