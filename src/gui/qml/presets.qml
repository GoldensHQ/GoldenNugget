// iOS Presets page: autosave, preset editor, preset list and workflows.
// Context properties set by src/gui/ios/presets.py:
//   themePalette, texts, presetController, presetModel.
// Model roles: rowName, rowDescription, rowSubtitle.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: content.implicitHeight + 32 + bottomInset
        boundsBehavior: Flickable.StopAtBounds
        clip: true

        ScrollBar.vertical: AppScrollBar {
            anchors.right: parent.right
            anchors.rightMargin: 4
        }

        SmoothWheel {
            flickable: flick
        }

        ColumnLayout {
            id: content
            x: 16
            y: 16
            width: flick.width - 32
            spacing: 8

            // ----- section header -----
            Text {
                Layout.fillWidth: true
                text: texts.sectionPresets.toUpperCase()
                color: themePalette.muted
                font.pixelSize: 12
                font.letterSpacing: 0.7
                font.weight: Font.DemiBold
            }

            Text {
                Layout.fillWidth: true
                text: texts.intro
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            // ----- autosave card -----
            Rectangle {
                Layout.fillWidth: true
                Layout.topMargin: 4
                height: autosaveRow.implicitHeight + 20
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                RowLayout {
                    id: autosaveRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 12

                    Text {
                        Layout.fillWidth: true
                        text: texts.autosave
                        color: themePalette.text
                        font.pixelSize: 15
                        wrapMode: Text.WordWrap
                    }

                    Rectangle {
                        Layout.preferredWidth: 44
                        Layout.preferredHeight: 26
                        radius: 13
                        color: presetController.autosave
                               ? themePalette.accent : themePalette.track

                        Rectangle {
                            width: 22
                            height: 22
                            radius: 11
                            y: 2
                            x: presetController.autosave ? 20 : 2
                            color: "#ffffff"
                            Behavior on x {
                                NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: presetController.setAutosave(!presetController.autosave)
                        }
                    }
                }
            }

            // ----- catalog card -----
            Rectangle {
                Layout.fillWidth: true
                height: catalogRow.implicitHeight + 20
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                RowLayout {
                    id: catalogRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 12

                    Text {
                        Layout.fillWidth: true
                        text: texts.catalogCard
                        color: themePalette.text
                        font.pixelSize: 15
                        wrapMode: Text.WordWrap
                    }

                    Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: browseLabel.implicitWidth + 24
                        radius: 8
                        color: browseHover.containsMouse
                               ? themePalette.surfaceHover : themePalette.chip
                        border.width: 1
                        border.color: themePalette.border

                        Text {
                            id: browseLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: texts.browseCatalog
                            color: themePalette.text
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: browseHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: presetController.trigger("browseCatalog")
                        }
                    }
                }
            }

            // ----- editor card -----
            Rectangle {
                Layout.fillWidth: true
                height: editorColumn.implicitHeight + 24
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                ColumnLayout {
                    id: editorColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 8

                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8

                        TextField {
                            id: nameField
                            Layout.fillWidth: true
                            Layout.preferredWidth: 2
                            text: presetController.draftName
                            placeholderText: texts.presetNamePlaceholder
                            placeholderTextColor: themePalette.muted
                            color: themePalette.text
                            font.pixelSize: 14
                            selectByMouse: true
                            onTextEdited: presetController.setDraftName(text)
                            background: Rectangle {
                                color: themePalette.input
                                radius: 10
                                border.width: 1
                                border.color: nameField.activeFocus
                                              ? themePalette.accent : themePalette.border
                            }
                        }

                        TextField {
                            id: descriptionField
                            Layout.fillWidth: true
                            Layout.preferredWidth: 3
                            text: presetController.draftDescription
                            placeholderText: texts.descriptionPlaceholder
                            placeholderTextColor: themePalette.muted
                            color: themePalette.text
                            font.pixelSize: 14
                            selectByMouse: true
                            onTextEdited: presetController.setDraftDescription(text)
                            background: Rectangle {
                                color: themePalette.input
                                radius: 10
                                border.width: 1
                                border.color: descriptionField.activeFocus
                                              ? themePalette.accent : themePalette.border
                            }
                        }
                    }

                    Connections {
                        target: presetController
                        function onDraftCleared() {
                            nameField.text = ""
                            descriptionField.text = ""
                        }
                    }

                    Rectangle {
                        Layout.fillWidth: true
                        Layout.preferredHeight: 48
                        radius: 14
                        color: saveHover.containsMouse
                               ? themePalette.accentHover : themePalette.accent

                        Text {
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: texts.savePreset
                            color: themePalette.onAccent
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: saveHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: presetController.trigger("save")
                        }
                    }
                }
            }

            // ----- saved presets -----
            Text {
                Layout.fillWidth: true
                Layout.topMargin: 6
                text: texts.sectionSaved.toUpperCase()
                color: themePalette.muted
                font.pixelSize: 12
                font.letterSpacing: 0.7
                font.weight: Font.DemiBold
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: [
                        { label: texts.load, action: "load", danger: false },
                        { label: texts.delete, action: "delete", danger: true },
                        { label: texts.refresh, action: "refresh", danger: false }
                    ]

                    delegate: Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: rowLabel.implicitWidth + 24
                        radius: 8
                        color: rowHover.containsMouse
                               ? themePalette.surfaceHover : themePalette.chip
                        border.width: 1
                        border.color: themePalette.border

                        Text {
                            id: rowLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: modelData.label
                            color: modelData.danger
                                   ? themePalette.dangerText : themePalette.text
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: rowHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: presetController.trigger(modelData.action)
                        }
                    }
                }
                Item { Layout.fillWidth: true }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: [
                        { label: texts.export, action: "export" },
                        { label: texts.partialExport, action: "partialExport" },
                        { label: texts.importPreset, action: "import" },
                        { label: texts.shareCode, action: "share" },
                        { label: texts.importCode, action: "importCode" },
                        { label: texts.submitCatalog, action: "submitToCatalog" }
                    ]

                    delegate: Rectangle {
                        Layout.preferredHeight: 32
                        Layout.preferredWidth: xferLabel.implicitWidth + 24
                        radius: 8
                        color: xferHover.containsMouse
                               ? themePalette.surfaceHover : themePalette.chip
                        border.width: 1
                        border.color: themePalette.border

                        Text {
                            id: xferLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: modelData.label
                            color: themePalette.text
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: xferHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: presetController.trigger(modelData.action)
                        }
                    }
                }
                Item { Layout.fillWidth: true }
            }

            // ----- preset rows -----
            Repeater {
                id: presetRepeater
                model: presetModel

                delegate: Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: rowColumn.implicitHeight + 16
                    radius: 8
                    color: presetController.selectedIndex === index
                           ? themePalette.surfaceHover : themePalette.input
                    border.width: 1
                    border.color: presetController.selectedIndex === index
                                  ? themePalette.accent : themePalette.border

                    Column {
                        id: rowColumn
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.leftMargin: 10
                        anchors.rightMargin: 10
                        spacing: 2

                        Text {
                            width: parent.width
                            text: rowName
                            color: themePalette.text
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Text {
                            visible: rowDescription.length > 0
                            width: parent.width
                            text: rowDescription
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }
                        Text {
                            visible: rowSubtitle.length > 0
                            width: parent.width
                            text: rowSubtitle
                            color: themePalette.muted
                            font.pixelSize: 11
                            elide: Text.ElideRight
                        }
                    }

                    MouseArea {
                        anchors.fill: parent
                        hoverEnabled: true
                        cursorShape: Qt.PointingHandCursor
                        onClicked: presetController.selectRow(index)
                        onDoubleClicked: {
                            presetController.selectRow(index)
                            presetController.trigger("load")
                        }
                    }
                }
            }

            Text {
                Layout.fillWidth: true
                Layout.topMargin: 8
                visible: presetRepeater.count === 0
                text: texts.empty
                color: themePalette.muted
                font.pixelSize: 13
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
            }
        }
    }
}
