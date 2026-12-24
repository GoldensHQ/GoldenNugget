// Community preset catalog: presets/templates on the left, the selected entry
// with its risk verdict on the right.
// Context properties set by src/gui/dialogs/preset_catalog.py:
//   themePalette, catalogController, texts, embedded.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg
    focus: true

    Keys.onEscapePressed: (event) => {
        catalogController.closeDialog()
        event.accepted = true
    }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: embedded ? 16 : 24
        spacing: 10

        Text {
            Layout.fillWidth: true
            visible: !embedded
            text: texts.heading
            color: themePalette.text
            font.pixelSize: 20
            font.weight: Font.DemiBold
            wrapMode: Text.WordWrap
        }

        Text {
            Layout.fillWidth: true
            text: texts.intro
            color: themePalette.muted
            font.pixelSize: 13
            wrapMode: Text.WordWrap
        }

        // ----- presets / templates -----
        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            SegmentedFilter {
                Layout.fillWidth: true
                model: [
                    { label: texts.presets, value: "presets" },
                    { label: texts.templates, value: "templates" }
                ]
                currentValue: catalogController.showingTemplates ? "templates" : "presets"
                onActivated: function (index, value) {
                    catalogController.setKind(value)
                }
            }
        }

        // ----- search / compatibility / refresh -----
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            TextField {
                id: searchField
                Layout.fillWidth: true
                Layout.preferredHeight: 38
                placeholderText: texts.search
                placeholderTextColor: themePalette.muted
                color: themePalette.text
                font.pixelSize: 13
                selectByMouse: true
                onTextChanged: catalogController.setSearch(text)
                background: Rectangle {
                    color: themePalette.input
                    radius: themePalette.original ? 10 : themePalette.metrics.small
                    border.width: 1
                    border.color: searchField.activeFocus
                                  ? themePalette.accent : themePalette.border
                }
            }

            CheckBox {
                visible: catalogController.compatibleVisible
                checked: catalogController.compatibleChecked
                text: texts.compatibleOnly
                font.pixelSize: 13
                palette.windowText: themePalette.text
                onToggled: catalogController.setCompatibleOnly(checked)
            }

            ActionSurface {
                Layout.preferredWidth: refreshLabel.implicitWidth + 28
                Layout.preferredHeight: 36
                originalRadius: 10
                enabled: catalogController.refreshEnabled
                opacity: enabled ? 1.0 : 0.5
                color: refreshHover.containsMouse && enabled
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: refreshLabel
                    anchors.centerIn: parent
                    text: texts.refresh
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: refreshHover
                    anchors.fill: parent
                    enabled: catalogController.refreshEnabled
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: catalogController.refresh()
                }
            }
        }

        Text {
            Layout.fillWidth: true
            visible: catalogController.statusVisible
            text: catalogController.statusText
            color: themePalette.muted
            font.pixelSize: 12
            wrapMode: Text.WordWrap
            textFormat: Text.PlainText
        }

        // ----- list + detail -----
        RowLayout {
            Layout.fillWidth: true
            Layout.fillHeight: true
            spacing: 16

            Rectangle {
                Layout.preferredWidth: 320
                Layout.fillHeight: true
                radius: themePalette.original ? 10 : themePalette.metrics.small
                color: themePalette.input

                ListView {
                    id: entryList
                    anchors.fill: parent
                    anchors.margins: 4
                    clip: true
                    spacing: 2
                    model: catalogController.rows
                    boundsBehavior: Flickable.StopAtBounds

                    ScrollBar.vertical: ScrollBar {
                        policy: ScrollBar.AsNeeded
                        width: 10
                        padding: 2
                        background: Item {}
                        contentItem: Rectangle {
                            implicitWidth: 5
                            radius: 2.5
                            color: themePalette.track
                        }
                    }

                    delegate: Rectangle {
                        id: entryRow
                        required property var modelData
                        width: entryList.width
                        height: rowColumn.implicitHeight + 12
                        radius: 6
                        color: modelData.id === catalogController.selectedId
                               ? themePalette.surfaceHover : "transparent"

                        Column {
                            id: rowColumn
                            anchors.left: parent.left
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            anchors.leftMargin: 8
                            anchors.rightMargin: 8
                            spacing: 1

                            Text {
                                width: parent.width
                                text: entryRow.modelData.name
                                color: themePalette.text
                                font.pixelSize: 13
                                font.weight: Font.DemiBold
                                elide: Text.ElideRight
                            }
                            Text {
                                width: parent.width
                                text: entryRow.modelData.author + entryRow.modelData.mark
                                color: themePalette.muted
                                font.pixelSize: 11
                                elide: Text.ElideRight
                            }
                        }

                        MouseArea {
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: catalogController.selectEntry(entryRow.modelData.id)
                        }
                    }
                }

                Text {
                    anchors.centerIn: parent
                    visible: entryList.count === 0
                    width: parent.width - 24
                    text: catalogController.showingTemplates ? texts.noTemplates : texts.noPresets
                    color: themePalette.muted
                    font.pixelSize: 13
                    horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.WordWrap
                }
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.fillHeight: true
                spacing: 8

                Text {
                    Layout.fillWidth: true
                    text: catalogController.titleText
                    color: themePalette.text
                    font.pixelSize: 18
                    font.weight: Font.DemiBold
                    wrapMode: Text.WordWrap
                }

                Text {
                    Layout.fillWidth: true
                    text: catalogController.metaText
                    color: themePalette.muted
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                }

                Text {
                    Layout.fillWidth: true
                    visible: catalogController.descriptionVisible
                    text: catalogController.descriptionText
                    color: themePalette.text
                    font.pixelSize: 14
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                }

                Text {
                    Layout.fillWidth: true
                    visible: catalogController.writesVisible
                    text: catalogController.writesText
                    color: themePalette.muted
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                    textFormat: Text.PlainText
                }

                // ----- risk verdict -----
                Rectangle {
                    visible: catalogController.riskVisible
                    Layout.fillWidth: true
                    implicitHeight: riskBody.implicitHeight + 20
                    radius: themePalette.original ? 10 : themePalette.metrics.small
                    color: themePalette.card
                    border.width: 1
                    border.color: themePalette.border

                    Rectangle {
                        anchors.left: parent.left
                        anchors.top: parent.top
                        anchors.bottom: parent.bottom
                        width: 4
                        radius: 2
                        color: catalogController.riskColor
                    }

                    ColumnLayout {
                        id: riskBody
                        anchors.fill: parent
                        anchors.leftMargin: 18
                        anchors.rightMargin: 14
                        anchors.topMargin: 10
                        anchors.bottomMargin: 10
                        spacing: 4

                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            Text {
                                text: "●"
                                color: catalogController.riskColor
                                font.pixelSize: 15
                            }
                            Text {
                                Layout.fillWidth: true
                                text: catalogController.riskTitle
                                color: themePalette.text
                                font.pixelSize: 15
                                font.weight: Font.Bold
                                wrapMode: Text.WordWrap
                            }
                        }

                        Repeater {
                            model: catalogController.riskFactors
                            delegate: Text {
                                required property string modelData
                                Layout.fillWidth: true
                                text: modelData
                                color: themePalette.muted
                                font.pixelSize: 13
                                wrapMode: Text.WordWrap
                                textFormat: Text.PlainText
                            }
                        }
                    }
                }

                Item { Layout.fillHeight: true }

                RowLayout {
                    Layout.fillWidth: true
                    spacing: 12

                    Item { Layout.fillWidth: true }

                    ActionSurface {
                        visible: catalogController.previewVisible
                        Layout.preferredWidth: previewLabel.implicitWidth + 32
                        Layout.preferredHeight: 44
                        originalRadius: 12
                        enabled: catalogController.importEnabled
                        opacity: enabled ? 1.0 : 0.5
                        color: previewHover.containsMouse && enabled
                               ? themePalette.surfaceHover : themePalette.card
                        border.width: 1
                        border.color: themePalette.border

                        Text {
                            id: previewLabel
                            anchors.centerIn: parent
                            text: texts.preview
                            color: themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: previewHover
                            anchors.fill: parent
                            enabled: catalogController.importEnabled
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: catalogController.preview()
                        }
                    }

                    ActionSurface {
                        Layout.preferredWidth: importLabel.implicitWidth + 40
                        Layout.preferredHeight: 44
                        originalRadius: 12
                        enabled: catalogController.importEnabled
                        opacity: enabled ? 1.0 : 0.5
                        color: importHover.containsMouse && enabled
                               ? themePalette.accentHover : themePalette.accent

                        Text {
                            id: importLabel
                            anchors.centerIn: parent
                            text: catalogController.importText
                            color: themePalette.onAccent
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: importHover
                            anchors.fill: parent
                            enabled: catalogController.importEnabled
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: catalogController.importEntry()
                        }
                    }
                }
            }
        }

        // ----- footer -----
        RowLayout {
            Layout.fillWidth: true
            spacing: 12

            ActionSurface {
                Layout.preferredWidth: repoLabel.implicitWidth + 28
                Layout.preferredHeight: 36
                originalRadius: 10
                color: repoHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: repoLabel
                    anchors.centerIn: parent
                    text: texts.howToSubmit
                    color: themePalette.text
                    font.pixelSize: 13
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: repoHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: catalogController.openRepo()
                }
            }

            Item { Layout.fillWidth: true }

            ActionSurface {
                visible: !embedded
                Layout.preferredWidth: closeLabel.implicitWidth + 40
                Layout.preferredHeight: 44
                originalRadius: 14
                color: closeHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: closeLabel
                    anchors.centerIn: parent
                    text: texts.close
                    color: themePalette.text
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: closeHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: catalogController.closeDialog()
                }
            }
        }
    }

    Component.onCompleted: {
        if (!embedded)
            forceActiveFocus()
    }
}
