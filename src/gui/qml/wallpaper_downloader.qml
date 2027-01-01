// Wallpaper downloader content, embedded in the shared bottom card.
// Context: controller, wallpaperModel, themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    function localFileUrl(path) {
        if (!path)
            return ""
        var p = path.replace(/\\/g, "/")
        if (/^[A-Za-z]:\//.test(p))
            return "file:///" + p
        return "file://" + p
    }

    ColumnLayout {
        anchors.fill: parent
        spacing: 10

        // Top row: source / category / search
        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            ComboBox {
                id: sourceCombo
                objectName: "wallpaperSourceCombo"
                model: controller.sourceLabels
                currentIndex: controller.sourceIndex
                onActivated: (index) => controller.onSourceChanged(index)
                Layout.preferredWidth: 170
                Layout.preferredHeight: 36
                background: Rectangle {
                    color: themePalette.input
                    radius: 10
                    border.width: 1
                    border.color: sourceCombo.activeFocus
                                  ? themePalette.accent : themePalette.border
                }
                contentItem: Text {
                    leftPadding: 12
                    rightPadding: sourceCombo.indicator.width + 6
                    text: sourceCombo.displayText
                    color: themePalette.text
                    font.pixelSize: 13
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
            }

            ComboBox {
                id: categoryCombo
                enabled: controller.categoryVisible
                model: [qsTr("Custom"), qsTr("Apple")]
                currentIndex: 0
                onCurrentTextChanged: controller.onCategoryChanged(currentText)
                Layout.preferredWidth: 130
                Layout.preferredHeight: 36
                visible: controller.categoryVisible
                background: Rectangle {
                    color: themePalette.input
                    radius: 10
                    border.width: 1
                    border.color: categoryCombo.activeFocus
                                  ? themePalette.accent : themePalette.border
                }
                contentItem: Text {
                    leftPadding: 12
                    rightPadding: categoryCombo.indicator.width + 6
                    text: categoryCombo.displayText
                    color: categoryCombo.enabled
                           ? themePalette.text : themePalette.muted
                    font.pixelSize: 13
                    verticalAlignment: Text.AlignVCenter
                    elide: Text.ElideRight
                }
            }

            // Add / remove custom sources.
            Rectangle {
                id: addSourceButton
                objectName: "wallpaperAddSourceButton"
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                radius: 10
                color: addSourceArea.containsMouse
                       ? themePalette.surfaceHover : themePalette.chip
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: "+"
                    color: themePalette.accent
                    font.pixelSize: 20
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: addSourceArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: controller.showAddSource()
                }
            }

            Rectangle {
                id: removeSourceButton
                visible: controller.canRemoveSource
                Layout.preferredWidth: 36
                Layout.preferredHeight: 36
                radius: 10
                color: removeSourceArea.containsMouse
                       ? themePalette.error : themePalette.chip
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: "\u2212"
                    color: themePalette.text
                    font.pixelSize: 20
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: removeSourceArea
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: controller.removeCurrentSource()
                }
            }

            TextField {
                id: searchField
                placeholderText: qsTr("Search wallpapers...")
                placeholderTextColor: themePalette.muted
                color: themePalette.text
                font.pixelSize: 13
                Layout.fillWidth: true
                Layout.preferredHeight: 36
                selectByMouse: true
                onTextChanged: controller.applySearch(text)
                background: Rectangle {
                    color: themePalette.input
                    radius: 10
                    border.width: 1
                    border.color: searchField.activeFocus
                                  ? themePalette.accent : themePalette.border
                }
            }
        }

        // Inline "add source" row
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 6
            visible: controller.addSourceVisible

            RowLayout {
                Layout.fillWidth: true
                spacing: 10

                TextField {
                    id: sourceInput
                    objectName: "wallpaperSourceInput"
                    Layout.fillWidth: true
                    Layout.preferredHeight: 36
                    placeholderText: qsTr("GitHub repo URL, raw YAML URL, or folder path")
                    placeholderTextColor: themePalette.muted
                    color: themePalette.text
                    font.pixelSize: 13
                    selectByMouse: true
                    onVisibleChanged: {
                        if (visible) {
                            text = ""
                            forceActiveFocus()
                        }
                    }
                    onAccepted: controller.addSource(text)
                    background: Rectangle {
                        color: themePalette.input
                        radius: 10
                        border.width: 1
                        border.color: sourceInput.activeFocus
                                      ? themePalette.accent : themePalette.border
                    }
                }

                Rectangle {
                    Layout.preferredWidth: 80
                    Layout.preferredHeight: 36
                    radius: 10
                    color: addConfirmArea.containsMouse
                           ? themePalette.accentHover : themePalette.accent

                    Text {
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: qsTr("Add")
                        color: themePalette.onAccent
                        font.pixelSize: 13
                        font.weight: Font.DemiBold
                    }
                    MouseArea {
                        id: addConfirmArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: controller.addSource(sourceInput.text)
                    }
                }

                Rectangle {
                    Layout.preferredWidth: 80
                    Layout.preferredHeight: 36
                    radius: 10
                    color: addCancelArea.containsMouse
                           ? themePalette.surfaceHover : themePalette.card
                    border.width: 1
                    border.color: themePalette.border

                    Text {
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: qsTr("Cancel")
                        color: themePalette.text
                        font.pixelSize: 13
                    }
                    MouseArea {
                        id: addCancelArea
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: controller.hideAddSource()
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                visible: text.length > 0
                text: controller.addSourceError
                color: themePalette.error
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }
        }

        // Status + progress
        Text {
            text: controller.statusText
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
            Layout.fillWidth: true
        }

        ProgressBar {
            id: progressBar
            visible: controller.progressVisible
            indeterminate: controller.progress < 0
            value: controller.progress >= 0 ? controller.progress : 0
            Layout.fillWidth: true
            Layout.preferredHeight: 6
            background: Rectangle {
                color: themePalette.chip
                radius: 3
            }
            contentItem: Item {
                Rectangle {
                    visible: !progressBar.indeterminate
                    width: Math.max(0, progressBar.visualPosition * parent.width)
                    height: parent.height
                    radius: 3
                    color: themePalette.accent
                }
            }
        }

        // Grid
        GridView {
            id: grid
            Layout.fillWidth: true
            Layout.fillHeight: true
            cellWidth: 150 + 12
            cellHeight: 300 + 12
            clip: true
            model: wallpaperModel
            cacheBuffer: 600

            // One wheel notch scrolls further than the stock Flickable step.
            SmoothWheel {
                flickable: grid
            }

            ScrollBar.vertical: AppScrollBar {}

            delegate: Rectangle {
                width: 150
                height: 300
                radius: 12
                color: themePalette.chip
                border.width: 1
                border.color: themePalette.border

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: controller.cardClicked(index)
                }

                ColumnLayout {
                    anchors.fill: parent
                    anchors.margins: 8
                    spacing: 4

                    AnimatedImage {
                        id: preview
                        Layout.fillWidth: true
                        Layout.preferredHeight: 200
                        fillMode: Image.PreserveAspectFit
                        source: root.localFileUrl(previewPath)
                        playing: visible && !controller.busy
                        Component.onCompleted: controller.requestPreview(index)
                    }

                    Text {
                        text: name
                        color: themePalette.text
                        font.pixelSize: 13
                        font.bold: true
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                    }

                    Text {
                        text: author
                        color: themePalette.muted
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                    }
                    Item { Layout.fillHeight: true }
                }
            }
        }
    }
}
