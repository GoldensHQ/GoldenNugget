// Developers / contributors card on the home screen.
// supportController comes from src/gui/ios/support_panel.py.

import QtQuick
import QtQuick.Layouts

Item {
    id: root

    property int contentHeight: content.implicitHeight + 36

    Rectangle {
        anchors.fill: parent
        radius: themePalette.original ? 20 : themePalette.metrics.card
        color: themePalette.card
        border.width: 1
        border.color: themePalette.border
    }

    ColumnLayout {
        id: content
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.leftMargin: 20
        anchors.rightMargin: 20
        anchors.topMargin: 18
        spacing: 18

        Text {
            Layout.fillWidth: true
            text: supportController.title
            color: themePalette.text
            font.pixelSize: 19
            font.weight: Font.DemiBold
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            Repeater {
                model: supportController.team
                delegate: Rectangle {
                    id: profile
                    required property var modelData
                    Layout.fillWidth: true
                    Layout.preferredWidth: 0
                    Layout.preferredHeight: 188
                    radius: themePalette.original ? 20 : themePalette.metrics.card
                    color: themePalette.chip
                    border.width: 1
                    border.color: themePalette.border

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.leftMargin: 14
                        anchors.rightMargin: 14
                        anchors.topMargin: 16
                        anchors.bottomMargin: 14
                        spacing: 8

                        SupportAvatar {
                            Layout.alignment: Qt.AlignHCenter
                            diameter: 88
                            kind: profile.modelData.avatarKind
                            source: profile.modelData.avatarSource
                            iconPath: profile.modelData.iconPath
                            iconColor: profile.modelData.iconColor
                            initial: profile.modelData.initial
                        }

                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: profile.modelData.name
                            color: themePalette.text
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            wrapMode: Text.WrapAnywhere
                        }

                        Text {
                            Layout.fillWidth: true
                            horizontalAlignment: Text.AlignHCenter
                            text: profile.modelData.role
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }
                        Item { Layout.fillHeight: true }
                    }

                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: supportController.openUrl(profile.modelData.url)
                    }
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: creditsColumn.implicitHeight + 36
            radius: themePalette.original ? 16 : themePalette.metrics.card
            color: themePalette.elevated
            border.width: 1
            border.color: themePalette.border

            ColumnLayout {
                id: creditsColumn
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                anchors.topMargin: 18
                spacing: 16

                Text {
                    Layout.fillWidth: true
                    text: supportController.creditsHeading
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap
                }

                GridLayout {
                    Layout.fillWidth: true
                    // Fill the card: two columns left half the width empty on
                    // a normal window, so the count follows the width.
                    columns: Math.max(1, Math.min(
                        4, Math.floor((width + 24) / 300)))
                    columnSpacing: 24
                    rowSpacing: 16

                    Repeater {
                        model: supportController.creditRows
                        delegate: Item {
                            id: credit
                            required property var modelData
                            Layout.fillWidth: true
                            Layout.preferredWidth: 0
                            Layout.preferredHeight: 52

                            RowLayout {
                                anchors.fill: parent
                                spacing: 12

                                SupportAvatar {
                                    diameter: 52
                                    kind: credit.modelData.avatarKind
                                    source: credit.modelData.avatarSource
                                    iconPath: credit.modelData.iconPath
                                    iconColor: credit.modelData.iconColor
                                    initial: credit.modelData.initial
                                    background: credit.modelData.posterboard
                                                ? "#f4a4ce" : "transparent"
                                }

                                ColumnLayout {
                                    Layout.fillWidth: true
                                    spacing: 4
                                    Layout.alignment: Qt.AlignVCenter

                                    Text {
                                        Layout.fillWidth: true
                                        text: credit.modelData.role
                                        color: themePalette.muted
                                        font.pixelSize: 12
                                        wrapMode: Text.WordWrap
                                    }
                                    Text {
                                        Layout.fillWidth: true
                                        text: credit.modelData.name
                                        color: themePalette.text
                                        font.pixelSize: 13
                                        font.weight: Font.Medium
                                        wrapMode: Text.WrapAnywhere
                                    }
                                }
                            }

                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: supportController.openUrl(credit.modelData.url)
                            }
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        text: supportController.translationsHeading
                        color: themePalette.text
                        font.pixelSize: 13
                        font.weight: Font.DemiBold

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: supportController.openTranslations()
                        }
                    }

                    Text {
                        visible: supportController.translationStatusVisible
                        Layout.fillWidth: true
                        text: supportController.translationStatus
                        color: themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                    }

                    GridLayout {
                        Layout.fillWidth: true
                        // Packed 52px avatars; the column count follows the
                        // width so a wide panel does not space them apart.
                        columns: Math.max(1, Math.floor((width + 8) / 60))
                        columnSpacing: 8
                        rowSpacing: 8

                        Repeater {
                            model: supportController.translations
                            delegate: Item {
                                id: translator
                                required property var modelData
                                Layout.preferredWidth: 52
                                Layout.preferredHeight: 52

                                SupportAvatar {
                                    anchors.fill: parent
                                    diameter: 52
                                    kind: translator.modelData.avatarKind
                                    source: translator.modelData.avatarSource
                                    iconPath: translator.modelData.iconPath
                                    iconColor: translator.modelData.iconColor
                                    initial: translator.modelData.initial
                                }

                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: supportController.openUrl(translator.modelData.url)
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
