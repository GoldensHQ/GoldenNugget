// Live session-log viewer.
// Context properties set by src/gui/dialogs/log_viewer.py:
//   themePalette, logViewerController (logText/statusText/follow), titleText,
//   pathText, searchPlaceholder, levelLabels, levelRanks, liveText,
//   followTooltip, emptyText, monoFamily, reloadText, reloadTooltip,
//   openFileText, openFileTooltip, openFolderText, openFolderTooltip,
//   copyText, copyTooltip, diagnosticsText, closeText.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 12

        Text {
            Layout.fillWidth: true
            text: titleText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
        }

        TextEdit {
            Layout.fillWidth: true
            readOnly: true
            selectByMouse: true
            text: pathText
            textFormat: TextEdit.PlainText
            wrapMode: TextEdit.Wrap
            color: themePalette.muted
            font.pixelSize: 12
            Layout.preferredHeight: contentHeight
        }

        // ----- filters -----
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            TextField {
                id: searchField
                Layout.fillWidth: true
                placeholderText: searchPlaceholder
                placeholderTextColor: themePalette.muted
                color: themePalette.text
                font.pixelSize: 13
                onTextChanged: logViewerController.setSearch(text)
                background: Rectangle {
                    color: themePalette.input
                    radius: themePalette.original ? 10 : themePalette.metrics.small
                    border.width: 1
                    border.color: themePalette.border
                }
            }

            ComboBox {
                id: levelCombo
                Layout.preferredWidth: 130
                model: levelLabels
                currentIndex: 0
                onCurrentIndexChanged: logViewerController.setLevel(currentIndex)
            }

            RowLayout {
                spacing: 6

                Text {
                    text: liveText
                    color: themePalette.text
                    font.pixelSize: 13
                }

                Switch {
                    id: followSwitch
                    checked: logViewerController.follow
                    onToggled: {
                        logViewerController.setFollow(checked)
                        if (checked) {
                            flick.stickToBottom = true
                            Qt.callLater(function() {
                                flick.contentY = Math.max(
                                    0, flick.contentHeight - flick.height)
                            })
                        }
                    }
                }

                ToolTip.visible: followHover.hovered
                ToolTip.text: followTooltip
                HoverHandler { id: followHover }
            }
        }

        // ----- log text -----
        Rectangle {
            Layout.fillWidth: true
            Layout.fillHeight: true
            color: themePalette.input
            radius: themePalette.original ? 10 : themePalette.metrics.small
            border.width: 1
            border.color: themePalette.border
            clip: true

            Flickable {
                id: flick
                anchors.fill: parent
                anchors.margins: 8
                clip: true
                contentWidth: Math.max(width, logContent.implicitWidth)
                contentHeight: logContent.height
                boundsBehavior: Flickable.StopAtBounds
                property bool stickToBottom: true

                onContentYChanged: stickToBottom = atYEnd
                onMovementEnded: stickToBottom = atYEnd

                Text {
                    id: logContent
                    width: Math.max(flick.width, implicitWidth)
                    text: logViewerController.logText
                    color: themePalette.text
                    font.family: monoFamily
                    font.pixelSize: 12
                    textFormat: Text.PlainText
                    wrapMode: Text.NoWrap
                    onTextChanged: {
                        if (flick.stickToBottom) {
                            Qt.callLater(function() {
                                flick.contentY = Math.max(
                                    0, flick.contentHeight - flick.height)
                            })
                        }
                    }
                }

                ScrollBar.vertical: ScrollBar { policy: ScrollBar.AsNeeded }
            }

            Text {
                anchors.centerIn: parent
                visible: logViewerController.logText.length === 0
                text: emptyText
                color: themePalette.muted
                font.pixelSize: 13
            }
        }

        Text {
            Layout.fillWidth: true
            text: logViewerController.statusText
            color: themePalette.muted
            font.pixelSize: 12
        }

        // ----- action buttons -----
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            ActionSurface {
                Layout.preferredWidth: reloadLabel.implicitWidth + 24
                Layout.preferredHeight: 38
                originalRadius: 12
                color: reloadHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: reloadLabel
                    anchors.centerIn: parent
                    text: reloadText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                ToolTip.visible: reloadHover.containsMouse
                ToolTip.text: reloadTooltip
                MouseArea {
                    id: reloadHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: logViewerController.reload()
                }
            }

            ActionSurface {
                Layout.preferredWidth: openFileLabel.implicitWidth + 24
                Layout.preferredHeight: 38
                originalRadius: 12
                color: openFileHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: openFileLabel
                    anchors.centerIn: parent
                    text: openFileText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                ToolTip.visible: openFileHover.containsMouse
                ToolTip.text: openFileTooltip
                MouseArea {
                    id: openFileHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: logViewerController.openFile()
                }
            }

            ActionSurface {
                Layout.preferredWidth: openFolderLabel.implicitWidth + 24
                Layout.preferredHeight: 38
                originalRadius: 12
                color: openFolderHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: openFolderLabel
                    anchors.centerIn: parent
                    text: openFolderText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                ToolTip.visible: openFolderHover.containsMouse
                ToolTip.text: openFolderTooltip
                MouseArea {
                    id: openFolderHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: logViewerController.openFolder()
                }
            }

            ActionSurface {
                Layout.preferredWidth: copyLabel.implicitWidth + 24
                Layout.preferredHeight: 38
                originalRadius: 12
                color: copyHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: copyLabel
                    anchors.centerIn: parent
                    text: copyText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                ToolTip.visible: copyHover.containsMouse
                ToolTip.text: copyTooltip
                MouseArea {
                    id: copyHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: logViewerController.copyVisible()
                }
            }

            ActionSurface {
                Layout.preferredWidth: diagnosticsLabel.implicitWidth + 24
                Layout.preferredHeight: 38
                originalRadius: 12
                color: diagnosticsHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: diagnosticsLabel
                    anchors.centerIn: parent
                    text: diagnosticsText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: diagnosticsHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: logViewerController.exportDiagnostics()
                }
            }

            Item { Layout.fillWidth: true }

            ActionSurface {
                Layout.preferredWidth: closeLabel.implicitWidth + 32
                Layout.preferredHeight: 38
                originalRadius: 12
                color: closeHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: closeLabel
                    anchors.centerIn: parent
                    text: closeText
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: closeHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: logViewerController.closeDialog()
                }
            }
        }
    }
}
