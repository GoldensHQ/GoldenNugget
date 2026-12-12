import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    color: themeBgElevated

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: 16
        spacing: 12

        // Top row: source / category / search
        RowLayout {
            Layout.fillWidth: true
            spacing: 10

            ComboBox {
                id: sourceCombo
                model: [qsTr("All"), qsTr("Cowabunga"), qsTr("CaPlayground")]
                currentIndex: 0
                onCurrentIndexChanged: controller.onSourceChanged(currentIndex)
                Layout.preferredWidth: 150
            }

            ComboBox {
                id: categoryCombo
                enabled: sourceCombo.currentIndex === 1
                model: [qsTr("Custom"), qsTr("Apple")]
                currentIndex: 0
                onCurrentTextChanged: controller.onCategoryChanged(currentText)
                Layout.preferredWidth: 130
                visible: sourceCombo.currentIndex === 1
            }

            TextField {
                id: searchField
                placeholderText: qsTr("Search wallpapers...")
                Layout.fillWidth: true
                onTextChanged: controller.applySearch(text)
            }
        }

        // Status + progress
        Label {
            text: controller.statusText
            color: themeTextSecondary
            font.pixelSize: 13
            Layout.fillWidth: true
        }

        ProgressBar {
            id: progressBar
            visible: controller.progressVisible
            indeterminate: controller.progress < 0
            value: controller.progress >= 0 ? controller.progress : 0
            Layout.fillWidth: true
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
            WheelHandler {
                onWheel: (event) => {
                    const delta = event.pixelDelta.y !== 0
                                  ? event.pixelDelta.y
                                  : event.angleDelta.y * 2
                    grid.contentY = Math.max(0, Math.min(
                        grid.contentHeight - grid.height, grid.contentY - delta))
                }
            }

            ScrollBar.vertical: ScrollBar {
                policy: ScrollBar.AsNeeded
            }

            delegate: Rectangle {
                width: 150
                height: 300
                radius: 12
                color: themeBgSecondary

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
                        source: previewPath !== "" ? ("file://" + previewPath) : ""
                        playing: visible && !controller.busy
                        onStatusChanged: {
                            if (status === Image.Ready || status === Image.Error) {
                                // trigger load if not yet
                            }
                        }
                        Component.onCompleted: controller.requestPreview(index)
                    }

                    Text {
                        text: name
                        color: themeTextPrimary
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
                        color: themeTextSecondary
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

        // Close
        Button {
            text: qsTr("Close")
            Layout.alignment: Qt.AlignHCenter
            onClicked: controller.closeDialog()
        }
    }

    Component.onCompleted: controller.fetch()
}
