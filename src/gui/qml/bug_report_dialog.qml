// Advanced error reporter.
// Context properties set by src/gui/dialogs/bug_report_dialog.py:
//   themePalette, bugReportController, headingText, hintText, titlePlaceholder,
//   descriptionPlaceholder, stepsPlaceholder, screenshotLabel, captureText,
//   saveText, copyImageText, noScreenshotText, logText, copyReportText,
//   copyReportTooltip, sendText, sendTooltip, closeText.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 20
        spacing: 10

        Text {
            Layout.fillWidth: true
            text: headingText
            color: themePalette.text
            font.pixelSize: 18
            font.weight: Font.DemiBold
        }

        Text {
            Layout.fillWidth: true
            text: hintText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        TextField {
            id: titleField
            Layout.fillWidth: true
            placeholderText: titlePlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: themePalette.border
            }
        }

        TextArea {
            id: descriptionField
            Layout.fillWidth: true
            Layout.fillHeight: true
            Layout.minimumHeight: 90
            placeholderText: descriptionPlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            wrapMode: TextArea.Wrap
            selectByMouse: true
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: themePalette.border
            }
        }

        TextArea {
            id: stepsField
            Layout.fillWidth: true
            Layout.preferredHeight: 90
            placeholderText: stepsPlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            wrapMode: TextArea.Wrap
            selectByMouse: true
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: themePalette.border
            }
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Text {
                text: screenshotLabel
                color: themePalette.muted
                font.pixelSize: 13
            }

            ActionSurface {
                Layout.preferredWidth: captureLabel.implicitWidth + 28
                Layout.preferredHeight: 38
                originalRadius: 12
                color: captureHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: captureLabel
                    anchors.centerIn: parent
                    text: captureText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: captureHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: bugReportController.capture()
                }
            }

            ActionSurface {
                Layout.preferredWidth: saveLabel.implicitWidth + 28
                Layout.preferredHeight: 38
                originalRadius: 12
                color: saveHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: saveLabel
                    anchors.centerIn: parent
                    text: saveText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: saveHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: bugReportController.saveScreenshot()
                }
            }

            ActionSurface {
                Layout.preferredWidth: copyImageLabel.implicitWidth + 28
                Layout.preferredHeight: 38
                originalRadius: 12
                color: copyImageHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: copyImageLabel
                    anchors.centerIn: parent
                    text: copyImageText
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: copyImageHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: bugReportController.copyScreenshot()
                }
            }

            Item { Layout.fillWidth: true }
        }

        Rectangle {
            Layout.fillWidth: true
            Layout.preferredHeight: 170
            radius: themePalette.metrics.small
            color: themePalette.card
            border.width: 1
            border.color: themePalette.border
            clip: true

            Image {
                anchors.fill: parent
                anchors.margins: 2
                visible: bugReportController.hasScreenshot
                source: bugReportController.previewSource
                fillMode: Image.PreserveAspectFit
                cache: false
                asynchronous: true
            }

            Text {
                anchors.centerIn: parent
                visible: !bugReportController.hasScreenshot
                text: noScreenshotText
                color: themePalette.muted
                font.pixelSize: 13
            }
        }

        Text {
            Layout.fillWidth: true
            visible: text.length > 0
            text: bugReportController.savedPathText
            color: themePalette.muted
            font.pixelSize: 11
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        Text {
            Layout.fillWidth: true
            text: logText
            color: themePalette.muted
            font.pixelSize: 11
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            Item { Layout.fillWidth: true }

            ActionSurface {
                Layout.preferredWidth: copyReportLabel.implicitWidth + 28
                Layout.preferredHeight: 42
                originalRadius: 12
                color: copyReportHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: copyReportLabel
                    anchors.centerIn: parent
                    text: copyReportText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                ToolTip.visible: copyReportHover.containsMouse
                ToolTip.text: copyReportTooltip
                MouseArea {
                    id: copyReportHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: bugReportController.copyReport(
                        titleField.text, descriptionField.text, stepsField.text)
                }
            }

            ActionSurface {
                Layout.preferredWidth: sendLabel.implicitWidth + 28
                Layout.preferredHeight: 42
                originalRadius: 12
                color: sendHover.containsMouse
                       ? themePalette.accentHover : themePalette.accent

                Text {
                    id: sendLabel
                    anchors.centerIn: parent
                    text: sendText
                    color: themePalette.onAccent
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                ToolTip.visible: sendHover.containsMouse
                ToolTip.text: sendTooltip
                MouseArea {
                    id: sendHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: bugReportController.send(
                        titleField.text, descriptionField.text, stepsField.text)
                }
            }

            ActionSurface {
                Layout.preferredWidth: closeLabel.implicitWidth + 28
                Layout.preferredHeight: 42
                originalRadius: 12
                color: closeHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: closeLabel
                    anchors.centerIn: parent
                    text: closeText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: closeHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: bugReportController.closeDialog()
                }
            }
        }
    }
}
