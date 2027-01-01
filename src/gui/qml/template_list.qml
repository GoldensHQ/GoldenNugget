// Templates (community tweaks) page, drawn from TemplateListModel.
// themePalette / bottomInset are context properties set by
// src/gui/ios/templates_qml.py; templateController answers the row actions.
// Row kinds: 0 action, 1 builder, 2 template header, 3 previews, 4 banner,
// 5 note, 6 text field, 7 switch, 8 combo, 9 multi choice, 10 slider,
// 11 colour, 12 file, 13 section, 14 community tweak, 15 placeholder.

import QtQuick
import QtQuick.Controls 2.15

Item {
    id: root

    ListView {
        id: list
        objectName: "templateList"
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        anchors.topMargin: 16
        clip: true
        model: templateModel
        spacing: 0
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 800

        ScrollBar.vertical: AppScrollBar {}

        footer: Item {
            width: list.width
            height: bottomInset
        }

        // One wheel notch scrolls further than the stock Flickable step.
        SmoothWheel {
            flickable: list
        }

        delegate: Item {
            id: rowItem
            width: ListView.view ? ListView.view.width : 0
            height: {
                switch (rowType) {
                case 0: return importButton.height + 12
                case 1: return builderCard.height + 12
                case 2: return templateHeader.height + 8
                case 3: return previewBlock.height + 8
                case 4: return bannerText.height + 8
                case 5: return noteText.height + 8
                case 13: return sectionHeader.height
                case 15: return placeholderText.height + 80
                default: return card.height + 8
                }
            }

            // Local interaction state: the model is only refreshed when the
            // page changes something structural, so the delegates update
            // themselves while the user drags/types.
            property bool localChecked: rowChecked
            property int localSelected: rowSelected
            property string localValue: rowValue
            property var localItems: rowItems.slice()

            function sliderText(v) {
                if (rowFormat === "float")
                    return String(parseFloat((v / 1000).toFixed(3)))
                if (rowFormat === "value")
                    return String(parseFloat(v.toFixed(4)))
                return String(Math.round(v))
            }

            // ----- import button (action) -----
            Rectangle {
                id: importButton
                objectName: "templateImport"
                visible: rowType === 0
                x: 0
                width: parent.width
                height: 46
                radius: 14
                color: themePalette.accent

                Text {
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: rowTitle
                    color: "#ffffff"
                    font.pixelSize: 15
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: templateController.activate(rowKey)
                }
            }

            // ----- builder card -----
            Rectangle {
                id: builderCard
                objectName: "templateBuilder"
                visible: rowType === 1
                x: 0
                width: parent.width
                height: 88
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Row {
                    anchors.fill: parent
                    anchors.margins: 14
                    spacing: 12

                    Rectangle {
                        width: 48
                        height: 48
                        radius: 12
                        anchors.verticalCenter: parent.verticalCenter
                        color: themePalette.accent
                        Text {
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: "\u270E"
                            color: "#ffffff"
                            font.pixelSize: 22
                        }
                    }
                    Column {
                        width: parent.width - 48 - builderChevron.width - 36
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 3
                        Text {
                            width: parent.width
                            text: rowTitle
                            color: themePalette.text
                            font.pixelSize: 16
                            font.weight: Font.DemiBold
                            elide: Text.ElideRight
                        }
                        Text {
                            width: parent.width
                            text: rowSubtitle
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                        }
                    }
                    Text {
                        id: builderChevron
                        text: "\u203A"
                        color: themePalette.muted
                        font.pixelSize: 26
                        anchors.verticalCenter: parent.verticalCenter
                    }
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: templateController.activate(rowKey)
                }
            }

            // ----- template header -----
            Rectangle {
                id: templateHeader
                objectName: "templateHeader"
                visible: rowType === 2
                x: 0
                width: parent.width
                height: headerColumn.implicitHeight + 24
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Column {
                    id: headerColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 14
                    anchors.rightMargin: 8
                    spacing: 3

                    Row {
                        width: parent.width
                        spacing: 8

                        Text {
                            id: templateTitle
                            text: rowTitle
                            color: themePalette.text
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                            anchors.verticalCenter: parent.verticalCenter
                            width: Math.max(40, parent.width - domainChip.width
                                   - expandButton.width - deleteButton.width - 32)
                            elide: Text.ElideRight
                        }
                        Rectangle {
                            id: domainChip
                            visible: rowValue.length > 0
                            anchors.verticalCenter: parent.verticalCenter
                            width: Math.min(domainText.implicitWidth + 14, 160)
                            height: 20
                            radius: 6
                            color: themePalette.chip
                            Text {
                                id: domainText
                                anchors.fill: parent
                                anchors.leftMargin: 7
                                anchors.rightMargin: 7
                                verticalAlignment: Text.AlignVCenter
                                text: rowValue
                                color: themePalette.muted
                                font.pixelSize: 10
                                elide: Text.ElideRight
                            }
                        }
                        Item {
                            id: expandButton
                            objectName: "templateExpand"
                            width: 28
                            height: 28
                            anchors.verticalCenter: parent.verticalCenter
                            Text {
                                anchors.centerIn: parent
                                width: Math.max(0, parent.width - 16)
                                horizontalAlignment: Text.AlignHCenter
                                elide: Text.ElideRight
                                text: rowExpanded ? "\u25BE" : "\u25B8"
                                color: themePalette.muted
                                font.pixelSize: 14
                            }
                            MouseArea {
                                anchors.fill: parent
                                cursorShape: Qt.PointingHandCursor
                                onClicked: templateController.toggleTemplate(rowKey)
                            }
                        }
                        Item {
                            id: deleteButton
                            objectName: "templateDelete"
                            width: 28
                            height: 28
                            anchors.verticalCenter: parent.verticalCenter
                            Rectangle {
                                anchors.fill: parent
                                radius: 8
                                color: deleteMouse.containsMouse
                                       ? themePalette.error : themePalette.surfaceHover
                                Text {
                                    anchors.centerIn: parent
                                    text: "\u2715"
                                    color: deleteMouse.containsMouse
                                           ? "#ffffff" : themePalette.error
                                    font.pixelSize: 12
                                }
                            }
                            MouseArea {
                                id: deleteMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: templateController.removeTemplate(rowKey)
                            }
                        }
                    }
                    Text {
                        visible: rowSubtitle.length > 0
                        width: parent.width
                        text: rowSubtitle
                        color: themePalette.muted
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                }
            }

            // ----- preview images -----
            Item {
                id: previewBlock
                visible: rowType === 3
                x: 0
                width: parent.width
                height: rowImages.length > 0 ? 250 : 0

                Row {
                    id: horizontalPreviews
                    visible: rowLayout !== "stacked"
                    anchors.fill: parent
                    spacing: 8
                    Repeater {
                        model: rowImages
                        delegate: Image {
                            width: Math.max(1, (horizontalPreviews.width
                                   - (rowImages.length - 1) * 8)
                                   / Math.max(1, rowImages.length))
                            height: horizontalPreviews.height
                            fillMode: Image.PreserveAspectFit
                            source: modelData
                            visible: rowItems[index]
                            cache: false
                        }
                    }
                }
                Item {
                    id: stackedPreviews
                    visible: rowLayout === "stacked"
                    anchors.fill: parent
                    Repeater {
                        model: rowImages
                        delegate: Image {
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectFit
                            source: modelData
                            visible: rowItems[index]
                            cache: false
                        }
                    }
                }
            }

            // ----- banner -----
            Text {
                id: bannerText
                visible: rowType === 4
                x: 0
                width: parent.width
                text: rowTitle
                color: themePalette.accent
                font.pixelSize: 13
                font.weight: Font.DemiBold
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
            }

            // ----- plain note -----
            Text {
                id: noteText
                visible: rowType === 5
                x: 0
                width: parent.width
                text: rowTitle
                color: themePalette.muted
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }

            // ----- section header -----
            Item {
                id: sectionHeader
                visible: rowType === 13
                width: parent.width
                height: 40
                Text {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    text: rowTitle
                    color: themePalette.muted
                    font.pixelSize: 12
                    font.letterSpacing: 0.7
                    font.capitalization: Font.AllUppercase
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                }
                Rectangle {
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.bottom: parent.bottom
                    height: 1
                    color: themePalette.border
                }
            }

            // ----- empty state -----
            Text {
                id: placeholderText
                visible: rowType === 15
                y: 30
                width: parent.width
                text: rowTitle
                color: themePalette.muted
                font.pixelSize: 14
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
            }

            // ----- generic card (text field / switch / combo / multi /
            //       slider / colour / file / community tweak) -----
            Rectangle {
                id: card
                visible: rowType >= 6 && rowType <= 14 && rowType !== 13
                x: rowIndent
                width: parent.width - rowIndent
                height: cardColumn.implicitHeight + 22
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border
                opacity: rowEnabled ? 1.0 : 0.55

                Column {
                    id: cardColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 14
                    anchors.rightMargin: 12
                    spacing: 7

                    // title + the row's right-hand control
                    Item {
                        width: parent.width
                        height: Math.max(titleLabel.implicitHeight, trailing.height, 26)

                        Text {
                            id: titleLabel
                            visible: rowTitle.length > 0
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            width: Math.max(0, parent.width - trailing.width
                                   - (rowTitle.length > 0 ? 10 : 0))
                            text: rowTitle
                            color: themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                        }

                        Row {
                            id: trailing
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 8

                            // switch (plain option / community tweak)
                            Rectangle {
                                id: switchTrack
                                visible: rowType === 7 || rowType === 14
                                width: 44
                                height: 26
                                radius: 13
                                anchors.verticalCenter: parent.verticalCenter
                                color: rowItem.localChecked
                                       ? themePalette.accent : themePalette.track
                                Rectangle {
                                    width: 22
                                    height: 22
                                    radius: 11
                                    y: 2
                                    x: rowItem.localChecked ? 20 : 2
                                    color: "#ffffff"
                                    Behavior on x {
                                        NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
                                    }
                                }
                                MouseArea {
                                    objectName: "templateSwitch"
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        rowItem.localChecked = !rowItem.localChecked
                                        templateController.switchToggled(
                                            rowKey, rowItem.localChecked)
                                    }
                                }
                            }

                            // slider value
                            Text {
                                visible: rowType === 10
                                anchors.verticalCenter: parent.verticalCenter
                                text: rowItem.sliderText(sliderControl.value)
                                color: themePalette.muted
                                font.pixelSize: 12
                            }

                            // single-choice picker
                            Rectangle {
                                id: comboBox
                                visible: rowType === 8
                                anchors.verticalCenter: parent.verticalCenter
                                width: Math.min(220, Math.max(120,
                                                              comboText.implicitWidth + 36))
                                height: 30
                                radius: 8
                                color: themePalette.chip
                                Text {
                                    id: comboText
                                    anchors.left: parent.left
                                    anchors.leftMargin: 10
                                    anchors.right: comboArrow.left
                                    anchors.rightMargin: 6
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: rowItem.localValue
                                    color: themePalette.text
                                    font.pixelSize: 12
                                    elide: Text.ElideRight
                                }
                                Text {
                                    id: comboArrow
                                    anchors.right: parent.right
                                    anchors.rightMargin: 10
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: "\u25BE"
                                    color: themePalette.muted
                                    font.pixelSize: 10
                                }
                                MouseArea {
                                    objectName: "templateCombo"
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: comboPopup.open()
                                }

                                Popup {
                                    id: comboPopup
                                    x: 0
                                    y: comboBox.height + 4
                                    width: comboBox.width
                                    height: Math.min(320, comboList.contentHeight + 8)
                                    padding: 4
                                    modal: false
                                    closePolicy: Popup.CloseOnEscape | Popup.CloseOnPressOutside
                                    background: Rectangle {
                                        color: themePalette.card
                                        border.width: 1
                                        border.color: themePalette.border
                                        radius: 10
                                    }
                                    contentItem: ListView {
                                        id: comboList
                                        clip: true
                                        model: rowOptions
                                        boundsBehavior: Flickable.StopAtBounds
                                        delegate: Rectangle {
                                            width: comboList.width
                                            height: 32
                                            radius: 6
                                            color: optionMouse.containsMouse
                                                   ? themePalette.surfaceHover : "transparent"
                                            Text {
                                                anchors.left: parent.left
                                                anchors.leftMargin: 8
                                                anchors.right: parent.right
                                                anchors.rightMargin: 8
                                                anchors.verticalCenter: parent.verticalCenter
                                                text: modelData
                                                color: index === rowItem.localSelected
                                                       ? themePalette.accent : themePalette.text
                                                font.pixelSize: 12
                                                elide: Text.ElideRight
                                            }
                                            MouseArea {
                                                id: optionMouse
                                                anchors.fill: parent
                                                hoverEnabled: true
                                                cursorShape: Qt.PointingHandCursor
                                                onClicked: {
                                                    rowItem.localSelected = index
                                                    rowItem.localValue = modelData
                                                    templateController.comboSelected(
                                                        rowKey, index)
                                                    comboPopup.close()
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // colour swatch
                            Item {
                                visible: rowType === 11
                                anchors.verticalCenter: parent.verticalCenter
                                width: 40
                                height: 28
                                Rectangle {
                                    anchors.fill: parent
                                    radius: 8
                                    color: rowValue
                                    opacity: rowItems.length > 0
                                             ? Math.max(0.15, rowItems[0] / 255) : 1.0
                                    border.width: 1
                                    border.color: themePalette.border
                                }
                                MouseArea {
                                    objectName: "templateColor"
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: templateController.colorPicked(rowKey)
                                }
                            }

                            // file import / remove
                            Rectangle {
                                visible: rowType === 12
                                anchors.verticalCenter: parent.verticalCenter
                                width: fileButtonLabel.implicitWidth + 24
                                height: 30
                                radius: 8
                                color: themePalette.chip
                                Text {
                                    id: fileButtonLabel
                                    anchors.centerIn: parent
                                    width: Math.max(0, parent.width - 16)
                                    horizontalAlignment: Text.AlignHCenter
                                    elide: Text.ElideRight
                                    text: rowChecked && rowItems.length > 1
                                          ? rowItems[1] : rowSubtitle
                                    color: themePalette.text
                                    font.pixelSize: 12
                                }
                                MouseArea {
                                    objectName: "templateFileButton"
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: templateController.filePicked(rowKey)
                                }
                            }
                        }
                    }

                    // free text input (bundle id / option value / tweak value)
                    Rectangle {
                        visible: rowType === 6
                        width: parent.width
                        height: 36
                        radius: 8
                        color: themePalette.chip
                        TextInput {
                            id: cardInput
                            objectName: "templateInput"
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            verticalAlignment: TextInput.AlignVCenter
                            color: themePalette.text
                            font.pixelSize: 12
                            selectByMouse: true
                            clip: true
                            maximumLength: rowMaxLength > 0 ? rowMaxLength : 32767
                            text: rowValue
                            onTextEdited: templateController.textChanged(rowKey, text)
                        }
                    }

                    // multiple-choice list
                    Column {
                        visible: rowType === 9
                        width: parent.width
                        spacing: 2
                        Repeater {
                            model: rowOptions
                            delegate: Rectangle {
                                id: multiItem
                                width: parent.width
                                height: 30
                                radius: 6
                                color: multiMouse.containsMouse
                                       ? themePalette.surfaceHover : "transparent"
                                property bool checked: rowItem.localItems[index] === true
                                Row {
                                    anchors.fill: parent
                                    anchors.leftMargin: 6
                                    spacing: 8
                                    Rectangle {
                                        width: 16
                                        height: 16
                                        radius: 4
                                        anchors.verticalCenter: parent.verticalCenter
                                        color: multiItem.checked ? themePalette.accent : "transparent"
                                        border.width: 1
                                        border.color: multiItem.checked
                                                      ? themePalette.accent : themePalette.border
                                        Text {
                                            anchors.centerIn: parent
                                            visible: multiItem.checked
                                            text: "\u2713"
                                            color: "#ffffff"
                                            font.pixelSize: 10
                                        }
                                    }
                                    Text {
                                        text: modelData
                                        color: themePalette.text
                                        font.pixelSize: 12
                                        anchors.verticalCenter: parent.verticalCenter
                                        width: Math.max(0, parent.width - 24)
                                        elide: Text.ElideRight
                                    }
                                }
                                MouseArea {
                                    id: multiMouse
                                    anchors.fill: parent
                                    hoverEnabled: true
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        const items = rowItem.localItems.slice()
                                        items[index] = !items[index]
                                        rowItem.localItems = items
                                        templateController.multiToggled(rowKey, index)
                                    }
                                }
                            }
                        }
                    }

                    // slider
                    Slider {
                        id: sliderControl
                        objectName: "templateSlider"
                        visible: rowType === 10
                        width: parent.width
                        from: rowMin
                        to: rowMax
                        stepSize: Math.max(rowStep, 0.0001)
                        value: rowValue
                        onMoved: templateController.sliderMoved(
                            rowKey, rowSelected, value)
                    }

                    // selected file path
                    Text {
                        visible: rowType === 12 && rowChecked && rowValue.length > 0
                        width: parent.width
                        text: rowValue
                        color: themePalette.muted
                        font.pixelSize: 11
                        elide: Text.ElideMiddle
                    }

                    // notes under a community tweak (description / iOS / writes)
                    Text {
                        visible: rowType === 14 && rowSubtitle.length > 0
                        width: parent.width
                        text: rowSubtitle
                        color: themePalette.muted
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }

                    // placeholder under a text field (bundle id default / value)
                    Text {
                        visible: rowType === 6 && rowSubtitle.length > 0
                        width: parent.width
                        text: rowSubtitle
                        color: themePalette.muted
                        font.pixelSize: 11
                        wrapMode: Text.WordWrap
                    }
                }
            }
        }
    }
}
