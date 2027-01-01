// About GoldenNugget dialog.
// Context: aboutController (appName/versionText/descriptionText/creditsTitle/
// credits/links/okText), themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    Keys.onEscapePressed: (event) => {
        aboutController.reject()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 16

        RowLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignHCenter
            spacing: 14

            Image {
                Layout.preferredWidth: 80
                Layout.preferredHeight: 80
                source: "qrc:/credits/big_nugget.png"
                sourceSize.width: 80
                sourceSize.height: 80
                fillMode: Image.PreserveAspectFit
                smooth: true
            }

            ColumnLayout {
                spacing: 2

                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: aboutController.appName
                    color: themePalette.text
                    font.pixelSize: 28
                    font.weight: Font.Bold
                }
                Text {
                    Layout.alignment: Qt.AlignHCenter
                    text: aboutController.versionText
                    color: themePalette.muted
                    font.pixelSize: 15
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 1
            color: themePalette.divider
        }

        Text {
            Layout.fillWidth: true
            text: aboutController.descriptionText
            color: themePalette.muted
            font.pixelSize: 15
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        Text {
            Layout.fillWidth: true
            text: aboutController.creditsTitle
            color: themePalette.text
            font.pixelSize: 17
            font.weight: Font.DemiBold
        }

        ScrollView {
            id: creditsScroll
            Layout.fillWidth: true
            Layout.fillHeight: true
            clip: true
            contentWidth: availableWidth
            ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
            ScrollBar.vertical: AppScrollBar {
                parent: creditsScroll
                x: creditsScroll.width - width
                y: creditsScroll.topPadding
                height: creditsScroll.availableHeight
            }

            ColumnLayout {
                width: creditsScroll.availableWidth
                spacing: 8

                Repeater {
                    model: aboutController.credits
                    delegate: RowLayout {
                        id: creditRow
                        required property var modelData
                        Layout.fillWidth: true
                        spacing: 8

                        Text {
                            Layout.preferredWidth: 190
                            text: creditRow.modelData.title
                            color: themePalette.muted
                            font.pixelSize: 14
                            font.weight: Font.Medium
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            id: creditName
                            Layout.fillWidth: true
                            text: creditRow.modelData.name
                            color: themePalette.accent
                            font.pixelSize: 14
                            font.underline: creditHover.containsMouse
                            wrapMode: Text.WordWrap

                            MouseArea {
                                id: creditHover
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: aboutController.openUrl(
                                    creditRow.modelData.url)
                            }
                        }
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.alignment: Qt.AlignHCenter
            spacing: 24

            Repeater {
                model: aboutController.links
                delegate: Text {
                    required property var modelData
                    text: modelData.label
                    color: themePalette.accent
                    font.pixelSize: 14
                    font.weight: Font.Medium
                    font.underline: linkHover.containsMouse

                    MouseArea {
                        id: linkHover
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: aboutController.openUrl(modelData.url)
                    }
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            Rectangle {
                width: okLabel.implicitWidth + 36
                height: 42
                radius: 12
                color: okHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: okLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: aboutController.okText
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: okHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: aboutController.accept()
                }
            }
        }
    }
}
