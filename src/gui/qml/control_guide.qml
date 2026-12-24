// Guide card above a tweak section: what the page does + enabled counts.
// guideController comes from src/gui/ios/control_guide.py.

import QtQuick
import QtQuick.Layouts

Rectangle {
    id: root
    radius: themePalette.original ? 16 : themePalette.metrics.card
    color: themePalette.card
    border.width: 1
    border.color: themePalette.border
    implicitHeight: 136

    RowLayout {
        anchors.fill: parent
        anchors.leftMargin: 18
        anchors.rightMargin: 18
        anchors.topMargin: 13
        anchors.bottomMargin: 13
        spacing: 18

        ColumnLayout {
            Layout.fillWidth: true
            spacing: 7

            Text {
                Layout.fillWidth: true
                text: guideController.title
                color: themePalette.text
                font.pixelSize: 16
                font.weight: Font.DemiBold
                wrapMode: Text.WordWrap
            }

            Text {
                Layout.fillWidth: true
                text: guideController.description
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 18

                Repeater {
                    model: guideController.hints
                    delegate: RowLayout {
                        required property var modelData
                        spacing: 7

                        Image {
                            source: qmlIcons.url(modelData.iconPath,
                                                 themePalette.muted, 19)
                            sourceSize.width: 20
                            sourceSize.height: 20
                            Layout.preferredWidth: 20
                            Layout.preferredHeight: 20
                            fillMode: Image.PreserveAspectFit
                        }

                        Text {
                            text: modelData.text
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }
                    }
                }

                Item { Layout.fillWidth: true }
            }
        }

        Rectangle {
            Layout.preferredWidth: 1
            Layout.fillHeight: true
            color: themePalette.divider
        }

        ColumnLayout {
            Layout.alignment: Qt.AlignVCenter
            spacing: 8

            Text {
                text: guideController.enabledText
                color: themePalette.text
                font.pixelSize: 16
                font.weight: Font.DemiBold
            }

            Rectangle {
                Layout.preferredWidth: 48
                Layout.preferredHeight: 1
                color: themePalette.divider
            }

            Text {
                text: guideController.disabledText
                color: themePalette.muted
                font.pixelSize: 16
                font.weight: Font.DemiBold
            }
        }
    }
}
