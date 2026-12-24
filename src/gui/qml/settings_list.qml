// Settings page, drawn from SettingsListModel.
// themePalette / emptyHint / searchPlaceholder are context properties set by
// src/gui/ios/settings_qml.py; settingsController answers the row actions.
// Row kinds: 0 section, 1 switch, 2 action, 3 value, 4 combo, 5 accent,
// 6 buttons, 7 list, 8 collapse, 9 note, 10 text field, 11 appearance.

import QtQuick
import QtQuick.Controls 2.15

Item {
    id: root

    // Set from Python (the shared header's category pills): scrolls the list
    // so the section header at this row sits at the top.
    property int jumpTarget: -1
    onJumpTargetChanged: {
        if (jumpTarget < 0 || jumpTarget >= list.count)
            return
        list.positionViewAtIndex(jumpTarget, ListView.Beginning)
        jumpTarget = -1
    }

    // ----- search field (page chrome, drawn here instead of a QLineEdit) -----
    Item {
        id: searchBar
        width: parent.width
        height: 64

        TextField {
            id: searchField
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.top: parent.top
            anchors.bottom: parent.bottom
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            anchors.topMargin: 16
            anchors.bottomMargin: 8
            placeholderText: searchPlaceholder
            placeholderTextColor: themePalette.muted
            color: themePalette.text
            font.pixelSize: 14
            selectByMouse: true
            Accessible.name: searchPlaceholder
            background: Rectangle {
                color: themePalette.input
                radius: themePalette.original ? 10 : themePalette.metrics.small
                border.width: 1
                border.color: searchField.activeFocus
                              ? themePalette.accent : themePalette.border
            }
            onTextChanged: searchTimer.restart()
        }

        // Same 100 ms debounce the old IOSSearchField applied.
        Timer {
            id: searchTimer
            interval: 100
            onTriggered: settingsController.search(searchField.text)
        }
    }

    ListView {
        id: list
        objectName: "settingsList"
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.top: searchBar.bottom
        anchors.bottom: parent.bottom
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        clip: true
        model: settingsModel
        spacing: 0
        boundsBehavior: Flickable.StopAtBounds
        cacheBuffer: 800

        // Real, draggable scroll bar (the page is long: Advanced + developer).
        ScrollBar.vertical: ScrollBar {
            id: verticalBar
            objectName: "settingsScrollBar"
            policy: ScrollBar.AsNeeded
            width: 10
            padding: 2
            background: Item {}
            contentItem: Rectangle {
                implicitWidth: 5
                radius: 2.5
                color: themePalette.track
                opacity: verticalBar.pressed ? 1.0 : 0.7
            }
        }

        // Room at the end so the last rows can scroll clear of the dock.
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
            width: ListView.view ? Math.max(0, ListView.view.width - 12) : 0
            height: rowType === 11 ? appearanceLoader.height + 8 : rowType === 0
                    ? headerBlock.height
                    : rowType === 9
                      ? noteText.implicitHeight + 12
                      : card.height + themePalette.metrics.gap

            Loader {
                id: appearanceLoader
                width: parent.width
                active: rowType === 11
                sourceComponent: Component { AppearancePicker {} }
            }

            // ----- section header -----
            Item {
                id: headerBlock
                visible: rowType === 0
                width: parent.width
                height: 40

                Text {
                    anchors.left: parent.left
                    anchors.verticalCenter: parent.verticalCenter
                    width: parent.width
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

            // ----- plain note -----
            Text {
                id: noteText
                visible: rowType === 9
                width: parent.width
                text: rowTitle
                color: themePalette.muted
                font.pixelSize: 12
                wrapMode: Text.WordWrap
            }

            // ----- card (every other row) -----
            Rectangle {
                id: card
                visible: rowType !== 0 && rowType !== 9 && rowType !== 11
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.top: parent.top
                height: cardColumn.implicitHeight + 2 * themePalette.metrics.rowPadding
                radius: themePalette.metrics.card
                color: themePalette.card
                border.width: (rowType === 1 || rowType === 4 || rowType === 5)
                              && rowChecked ? 1 : themePalette.metrics.outline
                border.color: rowChecked ? themePalette.accent : themePalette.border
                opacity: rowEnabled ? 1.0 : 0.55

                MouseArea {
                    objectName: "settingsCardClick"
                    anchors.fill: parent
                    z: -1
                    enabled: !!(rowEnabled && (rowType === 2
                                               || (rowType === 8 && !settingsModel.searching)
                                               || (rowType === 1 && wholeCardToggle)))
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        if (rowType === 2)
                            settingsController.activate(rowKey)
                        else if (rowType === 8)
                            settingsController.setExpanded(rowKey, !rowExpanded)
                        else if (rowType === 1)
                            settingsController.toggle(rowKey, !rowChecked)
                    }
                }

                Column {
                    id: cardColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.leftMargin: 16
                    anchors.rightMargin: 16
                    spacing: 8

                    // title + the row's right-hand control
                    Item {
                        id: titleRow
                        width: parent.width
                        height: Math.max(titleText.implicitHeight, controls.height)

                        Text {
                            id: titleText
                            anchors.left: parent.left
                            anchors.verticalCenter: parent.verticalCenter
                            width: Math.max(0, parent.width - controls.width
                                   - (controls.width > 0 ? 10 : 0))
                            text: rowTitle
                            color: themePalette.text
                            font.pixelSize: 15
                            font.weight: Font.DemiBold
                            wrapMode: Text.WordWrap
                        }

                        Row {
                            id: controls
                            anchors.right: parent.right
                            anchors.verticalCenter: parent.verticalCenter
                            spacing: 8

                            // switch
                            SwitchTrack {
                                id: switchTrack
                                visible: rowType === 1
                                checked: rowChecked
                                opacity: rowEnabled ? 1.0 : 0.4
                                MouseArea {
                                    objectName: "settingsSwitch"
                                    anchors.fill: parent
                                    enabled: rowEnabled
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: settingsController.toggle(rowKey, !rowChecked)
                                }
                            }

                            // option picker
                            Rectangle {
                                id: comboBox
                                visible: rowType === 4
                                width: Math.min(220, Math.max(150,
                                                              comboText.implicitWidth + 36))
                                height: 32
                                radius: themePalette.metrics.small
                                color: themePalette.chip

                                Text {
                                    id: comboText
                                    anchors.left: parent.left
                                    anchors.leftMargin: 10
                                    anchors.right: comboArrow.left
                                    anchors.rightMargin: 6
                                    anchors.verticalCenter: parent.verticalCenter
                                    text: rowValue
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
                                    objectName: "settingsCombo"
                                    anchors.fill: parent
                                    enabled: rowEnabled
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: {
                                        if (!settingsController.openOptionMenu(rowKey))
                                            comboPopup.open()
                                    }
                                }

                                Popup {
                                    id: comboPopup
                                    objectName: "settingsComboPopup"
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
                                        radius: themePalette.original ? 10 : themePalette.metrics.small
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
                                                color: modelData === rowValue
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
                                                    settingsController.selectOption(rowKey, index)
                                                    comboPopup.close()
                                                }
                                            }
                                        }
                                    }
                                }
                            }

                            // tappable row chevron
                            Text {
                                visible: rowType === 2
                                text: "\u203A"
                                color: themePalette.muted
                                font.pixelSize: 20
                                anchors.verticalCenter: parent.verticalCenter
                            }

                            // collapse chevron
                            Text {
                                visible: rowType === 8
                                text: rowExpanded ? "\u25BE" : "\u25B8"
                                color: themePalette.muted
                                font.pixelSize: 14
                                anchors.verticalCenter: parent.verticalCenter
                            }
                        }
                    }

                    // value line
                    Text {
                        visible: rowType === 3 && rowValue.length > 0
                        width: parent.width
                        text: rowValue
                        color: rowEnabled ? themePalette.text : themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                    }

                    // description / hint
                    Text {
                        visible: rowSubtitle.length > 0
                        width: parent.width
                        text: rowSubtitle
                        color: themePalette.muted
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                    }

                    // accent colour circles
                    Row {
                        visible: rowType === 5
                        spacing: 10
                        Repeater {
                            model: rowColors
                            delegate: Rectangle {
                                width: 30
                                height: 30
                                radius: 15
                                color: modelData
                                border.width: rowItems[index] === rowValue ? 3 : 0
                                border.color: themePalette.text
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: settingsController.selectOption(rowKey, index)
                                }
                            }
                        }
                    }

                    // list items (saved ids)
                    Column {
                        id: itemsColumn
                        visible: rowType === 7
                        width: parent.width
                        spacing: 2
                        Repeater {
                            model: rowItems
                            delegate: Rectangle {
                                width: itemsColumn.width
                                height: itemText.implicitHeight + 10
                                radius: 6
                                color: index === rowSelected ? themePalette.chip : "transparent"
                                Text {
                                    id: itemText
                                    anchors.left: parent.left
                                    anchors.right: parent.right
                                    anchors.verticalCenter: parent.verticalCenter
                                    anchors.leftMargin: 6
                                    anchors.rightMargin: 6
                                    text: modelData
                                    color: rowEnabled ? themePalette.text : themePalette.muted
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: rowEnabled
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: settingsController.selectItem(rowKey, index)
                                }
                            }
                        }
                    }

                    // mini buttons
                    Row {
                        id: buttonsRow
                        visible: rowButtons.length > 0
                        spacing: 8
                        Repeater {
                            model: rowButtons
                            delegate: ActionSurface {
                                width: buttonText.implicitWidth + 24
                                height: 30
                                originalRadius: 8
                                color: themePalette.chip
                                opacity: rowEnabled ? 1.0 : 0.5
                                Text {
                                    id: buttonText
                                    anchors.centerIn: parent
                                    text: modelData
                                    color: themePalette.text
                                    font.pixelSize: 12
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    enabled: rowEnabled
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: settingsController.button(rowKey, index)
                                }
                            }
                        }
                    }

                    // free text input
                    Rectangle {
                        visible: rowType === 10
                        width: parent.width
                        height: 36
                        radius: themePalette.metrics.small
                        color: themePalette.chip
                        TextInput {
                            id: textInput
                            anchors.fill: parent
                            anchors.leftMargin: 10
                            anchors.rightMargin: 10
                            verticalAlignment: TextInput.AlignVCenter
                            color: themePalette.text
                            font.pixelSize: 12
                            selectByMouse: true
                            clip: true
                            onTextChanged: {
                                if (activeFocus)
                                    settingsController.textChanged(rowKey, text)
                            }
                        }
                        // Re-apply the model value while the field is not
                        // being edited (a reset must clear the visible text,
                        // but typing must not be overwritten).
                        Binding {
                            target: textInput
                            property: "text"
                            value: rowValue
                            when: !textInput.activeFocus
                        }
                    }
                }
            }
        }
    }

    Text {
        visible: list.count === 0
        anchors.centerIn: list
        width: parent.width - 60
        text: emptyHint
        color: themePalette.muted
        font.pixelSize: 13
        horizontalAlignment: Text.AlignHCenter
        wrapMode: Text.WordWrap
    }
}
