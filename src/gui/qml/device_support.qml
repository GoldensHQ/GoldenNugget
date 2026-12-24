// Device compatibility report.
// Context properties set by src/gui/dialogs/device_support.py:
//   themePalette, supportController (view), titleText, doneText.
// supportController.view = {deviceName, supported, badge, info, explanation,
//   counts:[{value,label}], hint, warning, sections:[{title, rows:[{kind,text}]}]}

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        Text {
            Layout.fillWidth: true
            text: titleText
            color: themePalette.text
            font.pixelSize: 20
            font.weight: Font.DemiBold
        }

        ScrollView {
            id: scroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical.policy: ScrollBar.AsNeeded

            ColumnLayout {
                width: scroll.availableWidth
                spacing: 14

                // ----- device card -----
                Rectangle {
                    Layout.fillWidth: true
                    implicitHeight: deviceBody.implicitHeight + 32
                    radius: themePalette.metrics.card
                    color: themePalette.card
                    border.width: 1
                    border.color: themePalette.border

                    ColumnLayout {
                        id: deviceBody
                        anchors.fill: parent
                        anchors.margins: 16
                        spacing: 10

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10

                            Text {
                                Layout.fillWidth: true
                                text: supportController.view.deviceName
                                color: themePalette.text
                                font.pixelSize: 16
                                font.weight: Font.DemiBold
                                wrapMode: Text.WordWrap
                            }

                            Rectangle {
                                Layout.alignment: Qt.AlignTop
                                implicitWidth: badgeText.implicitWidth + 20
                                implicitHeight: 26
                                radius: 13
                                color: themePalette.chip

                                Text {
                                    id: badgeText
                                    anchors.centerIn: parent
                                    text: supportController.view.badge
                                    color: supportController.view.supported
                                           ? themePalette.success : themePalette.error
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                }
                            }
                        }

                        Text {
                            Layout.fillWidth: true
                            text: supportController.view.info
                            color: themePalette.muted
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                            textFormat: Text.PlainText
                        }

                        Text {
                            Layout.fillWidth: true
                            text: supportController.view.explanation
                            color: themePalette.text
                            font.pixelSize: 13
                            wrapMode: Text.WordWrap
                            textFormat: Text.PlainText
                        }
                    }
                }

                // ----- count cards -----
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 10

                    Repeater {
                        model: supportController.view.counts
                        delegate: Rectangle {
                            required property var modelData
                            Layout.fillWidth: true
                            implicitHeight: 74
                            radius: themePalette.metrics.card
                            color: themePalette.card
                            border.width: 1
                            border.color: themePalette.border

                            ColumnLayout {
                                anchors.fill: parent
                                anchors.margins: 12
                                spacing: 4

                                Text {
                                    text: modelData.value
                                    color: themePalette.text
                                    font.pixelSize: 20
                                    font.weight: Font.DemiBold
                                }
                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.label
                                    color: themePalette.muted
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                }
                            }
                        }
                    }
                }

                Text {
                    Layout.fillWidth: true
                    text: supportController.view.hint
                    color: themePalette.muted
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                }

                Text {
                    Layout.fillWidth: true
                    visible: text.length > 0
                    text: supportController.view.warning
                    color: themePalette.warning
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                }

                // ----- collapsible sections -----
                Repeater {
                    model: supportController.view.sections
                    delegate: Rectangle {
                        id: sectionCard
                        required property var modelData
                        property bool expanded: false
                        Layout.fillWidth: true
                        implicitHeight: sectionBody.implicitHeight + 28
                        radius: themePalette.metrics.card
                        color: themePalette.card
                        border.width: 1
                        border.color: themePalette.border

                        ColumnLayout {
                            id: sectionBody
                            anchors.fill: parent
                            anchors.margins: 14
                            spacing: 6

                            Item {
                                Layout.fillWidth: true
                                Layout.preferredHeight: 24

                                RowLayout {
                                    anchors.fill: parent
                                    spacing: 8

                                    Text {
                                        Layout.fillWidth: true
                                        text: sectionCard.modelData.title
                                        color: themePalette.text
                                        font.pixelSize: 14
                                        font.weight: Font.DemiBold
                                        wrapMode: Text.WordWrap
                                    }
                                    Text {
                                        text: sectionCard.expanded ? "▾" : "▸"
                                        color: themePalette.muted
                                        font.pixelSize: 14
                                    }
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: sectionCard.expanded = !sectionCard.expanded
                                }
                            }

                            ColumnLayout {
                                Layout.fillWidth: true
                                visible: sectionCard.expanded
                                spacing: 4

                                Repeater {
                                    model: sectionCard.modelData.rows
                                    delegate: Text {
                                        required property var modelData
                                        Layout.fillWidth: true
                                        Layout.topMargin: modelData.kind === "category" ? 6 : 0
                                        text: modelData.text
                                        wrapMode: Text.WordWrap
                                        textFormat: Text.PlainText
                                        color: (modelData.kind === "reason"
                                                || modelData.kind === "empty")
                                               ? themePalette.muted : themePalette.text
                                        font.pixelSize: modelData.kind === "category" ? 14 : 13
                                        font.weight: (modelData.kind === "category"
                                                      || modelData.kind === "name")
                                                     ? Font.DemiBold : Font.Normal
                                    }
                                }
                            }
                        }
                    }
                }

                Item { Layout.preferredHeight: 4 }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 48
            radius: themePalette.metrics.card
            color: doneHover.containsMouse
                   ? themePalette.surfaceHover : themePalette.card
            border.width: 1
            border.color: themePalette.border

            Text {
                anchors.centerIn: parent
                text: doneText
                color: themePalette.text
                font.pixelSize: 15
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: doneHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: supportController.closeDialog()
            }
        }
    }
}
