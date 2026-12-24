// PosterBoard Video tab: freeze frame / video pickers, loop options and the
// export entry points. Context properties set by src/gui/ios/posterboard.py:
//   themePalette, texts, videoController.

import QtQuick
import QtQuick.Layouts

Flickable {
    id: root
    contentWidth: width
    contentHeight: column.implicitHeight + 32
    clip: true
    boundsBehavior: Flickable.StopAtBounds

    component CheckRow: Item {
        id: checkRow
        property string label
        property bool checked
        signal toggled(bool checked)

        implicitWidth: checkRowRow.implicitWidth
        implicitHeight: checkRowRow.implicitHeight

        // The controls live in a Row; the click surface is an overlay on the
        // Item instead of a Row child (anchors.fill is illegal inside Row).
        Row {
            id: checkRowRow
            spacing: 10

            Rectangle {
                width: 22
                height: 22
                radius: 6
                anchors.verticalCenter: parent.verticalCenter
                color: checkRow.checked ? themePalette.accent : themePalette.chip
                border.width: 1
                border.color: checkRow.checked ? themePalette.accent : themePalette.border

                Text {
                    anchors.centerIn: parent
                    visible: checkRow.checked
                    text: "\u2713"
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
            }
            Text {
                anchors.verticalCenter: parent.verticalCenter
                text: checkRow.label
                color: themePalette.text
                font.pixelSize: 14
            }
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: checkRow.toggled(!checkRow.checked)
        }
    }

    ColumnLayout {
        id: column
        x: 16
        y: 16
        width: root.width - 32
        spacing: 14

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: texts.thumbnail
                color: themePalette.text
                font.pixelSize: 14
                Layout.preferredWidth: 90
            }
            ActionSurface {
                Layout.fillWidth: true
                height: 40
                originalRadius: 10
                color: thumbHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    verticalAlignment: Text.AlignVCenter
                    text: videoController.thumbText
                    color: themePalette.text
                    font.pixelSize: 12
                    elide: Text.ElideMiddle
                }
                MouseArea {
                    id: thumbHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: videoController.chooseThumb()
                }
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: texts.videoFile
                color: themePalette.text
                font.pixelSize: 14
                Layout.preferredWidth: 90
            }
            ActionSurface {
                Layout.fillWidth: true
                height: 40
                originalRadius: 10
                color: videoHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.fill: parent
                    anchors.leftMargin: 12
                    anchors.rightMargin: 12
                    verticalAlignment: Text.AlignVCenter
                    text: videoController.videoText
                    color: themePalette.text
                    font.pixelSize: 12
                    elide: Text.ElideMiddle
                }
                MouseArea {
                    id: videoHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: videoController.chooseVideo()
                }
            }
        }

        Text {
            text: texts.options
            color: themePalette.muted
            font.pixelSize: 12
            font.letterSpacing: 0.7
            font.capitalization: Font.AllUppercase
            font.weight: Font.DemiBold
            Layout.topMargin: 4
        }

        CheckRow {
            label: texts.loop
            checked: videoController.loop
            onToggled: (checked) => videoController.setLoop(checked)
        }
        CheckRow {
            visible: videoController.reverseVisible
            label: texts.reverse
            checked: videoController.reverse
            onToggled: (checked) => videoController.setReverse(checked)
        }
        CheckRow {
            visible: videoController.foregroundVisible
            label: texts.foreground
            checked: videoController.foreground
            onToggled: (checked) => videoController.setForeground(checked)
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: texts.calcMode
                color: themePalette.text
                font.pixelSize: 14
                Layout.preferredWidth: 90
            }
            SegmentedFilter {
                model: [texts.linear, texts.discrete]
                currentValue: videoController.calcIndex
                onActivated: function (index, value) {
                    videoController.setCalcMode(index)
                }
            }
            Item { Layout.fillWidth: true }
        }

        ActionSurface {
            Layout.fillWidth: true
            Layout.topMargin: 4
            height: 44
            originalRadius: 12
            color: exportHover.containsMouse
                   ? themePalette.accentHover : themePalette.accent

            Text {
                anchors.centerIn: parent
                text: texts.exportVideo
                color: themePalette.onAccent
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
            MouseArea {
                id: exportHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: videoController.exportVideo()
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            ActionSurface {
                Layout.fillWidth: true
                height: 40
                originalRadius: 10
                color: discoverHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: texts.discover
                    color: themePalette.text
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: discoverHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: videoController.discover()
                }
            }
            ActionSurface {
                width: 90
                height: 40
                originalRadius: 10
                color: helpHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: texts.help
                    color: themePalette.text
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: helpHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: videoController.help()
                }
            }
        }
    }
}
