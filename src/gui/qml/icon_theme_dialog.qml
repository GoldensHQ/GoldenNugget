// Add Icon Theme form.
// Context properties set by src/gui/ios/icon_themes.py (IconThemeDialog):
//   themePalette, dialogController, texts (bundle/label/icon/hint/... labels),
//   initialBundleId, initialDisplayName, bundleReadOnly.
// dialogController owns validation (errorText), image picking and accept/cancel.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.elevated

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 24
        spacing: 10

        Text {
            text: texts.bundleLabel
            color: themePalette.muted
            font.pixelSize: 13
            Layout.fillWidth: true
        }

        TextField {
            id: bundleInput
            text: initialBundleId
            readOnly: bundleReadOnly
            placeholderText: "com.apple.mobilesafari"
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            Layout.fillWidth: true
            background: Rectangle {
                color: themePalette.input
                radius: 10
            }
        }

        Text {
            text: texts.labelLabel
            color: themePalette.muted
            font.pixelSize: 13
            Layout.fillWidth: true
            Layout.topMargin: 4
        }

        TextField {
            id: nameInput
            text: initialDisplayName
            placeholderText: texts.labelPlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            Layout.fillWidth: true
            background: Rectangle {
                color: themePalette.input
                radius: 10
            }
        }

        Text {
            text: texts.hint
            color: themePalette.muted
            font.pixelSize: 12
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
            Layout.topMargin: 4
        }

        RowLayout {
            Layout.fillWidth: true
            Layout.topMargin: 4
            spacing: 8

            Text {
                text: texts.iconLabel
                color: themePalette.muted
                font.pixelSize: 13
            }

            Rectangle {
                Layout.fillWidth: true
                height: 40
                radius: 10
                color: pickHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    verticalAlignment: Text.AlignVCenter
                    text: dialogController.iconName.length > 0
                          ? dialogController.iconName : texts.chooseImage
                    color: dialogController.iconName.length > 0
                           ? themePalette.text : themePalette.muted
                    font.pixelSize: 13
                    elide: Text.ElideRight
                }

                MouseArea {
                    id: pickHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.chooseIcon()
                }
            }
        }

        Text {
            text: dialogController.errorText
            visible: text.length > 0
            color: themePalette.error
            font.pixelSize: 12
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        Item { Layout.fillHeight: true }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Item { Layout.fillWidth: true }

            Rectangle {
                width: cancelLabel.implicitWidth + 32
                height: 40
                radius: 12
                color: cancelHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: cancelLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: texts.cancel
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: cancelHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.cancel()
                }
            }

            Rectangle {
                width: acceptLabel.implicitWidth + 32
                height: 40
                radius: 12
                color: acceptHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: acceptLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: texts.accept
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: acceptHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: dialogController.accept(
                        bundleInput.text, nameInput.text)
                }
            }
        }
    }
}
