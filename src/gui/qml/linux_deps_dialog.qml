// Linux USB dependency install progress dialog.
// Context properties set by src/gui/dialogs/linux_deps_dialog.py:
//   themePalette, depsController (statusText/outputText/running/indeterminate/
//   progress/closeEnabled), titleText, outputLabel, closeText.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 22
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: titleText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
        }

        Text {
            Layout.fillWidth: true
            text: depsController.statusText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        ProgressBar {
            Layout.fillWidth: true
            implicitHeight: 10
            indeterminate: depsController.indeterminate
            from: 0
            to: 1
            value: depsController.progress

            background: Rectangle {
                implicitHeight: 10
                radius: 5
                color: themePalette.chip
            }
            contentItem: Item {
                visible: !depsController.indeterminate
                Rectangle {
                    width: parent.width * depsController.progress
                    height: parent.height
                    radius: 5
                    color: depsController.progress >= 1
                           ? themePalette.success : themePalette.error
                }
            }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            radius: 10
            color: themePalette.input
            border.width: 1
            border.color: themePalette.border
            clip: true

            ScrollView {
                id: scroll
                anchors.fill: parent
                anchors.margins: 8
                clip: true
                contentWidth: availableWidth
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                ScrollBar.vertical: AppScrollBar {
                    parent: scroll
                    x: scroll.width - width
                    y: scroll.topPadding
                    height: scroll.availableHeight
                }

                TextEdit {
                    width: scroll.availableWidth
                    readOnly: true
                    selectByMouse: true
                    text: depsController.outputText
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.WrapAnywhere
                    color: themePalette.text
                    font.pixelSize: 12
                    Accessible.name: outputLabel
                    onTextChanged: Qt.callLater(function() {
                        scroll.contentY = Math.max(
                            0, scroll.contentHeight - scroll.height)
                    })
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true

            Item { Layout.fillWidth: true }

            Rectangle {
                Layout.preferredWidth: closeLabel.implicitWidth + 36
                Layout.preferredHeight: 42
                radius: 12
                enabled: depsController.closeEnabled
                opacity: enabled ? 1.0 : 0.5
                color: closeHover.containsMouse && enabled
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: closeLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: closeText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: closeHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: depsController.closeDialog()
                }
            }
        }
    }
}
