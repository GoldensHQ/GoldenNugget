import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// Bottom card — slides up from the window's bottom edge.
// Mounted as an overlay on the page stack root (like the dock), drawn above
// every page. The card covers 75% of the window and starts off-screen
// (y = parent.height), then animates into place when ``isOpen`` becomes true.
Item {
    id: root
    objectName: "bottomCardRoot"

    property bool isOpen: false
    property bool closable: true
    property string title: ""
    property string placeholder: ""
    property var buttons: []
    property bool confirmEnabled: true

    property bool inputVisible: false
    property bool inputPassword: false
    property string inputText: ""
    property string inputPlaceholder: ""
    property string inputHint: ""
    property int inputMaxLength: 0

    property bool choiceVisible: false
    property var choiceRows: []
    property bool choiceSearchable: false
    property string choiceSearchPlaceholder: ""
    property string choiceQuery: ""

    property var contentItem: null
    // Python's setProperty(..., None) reaches QML as undefined. Treat both
    // null and undefined as "no custom content" so a reset card cannot leave
    // the standard prompt/choice/button rows hidden.
    readonly property bool hasContent: root.contentItem !== null
        && root.contentItem !== undefined

    property bool colorVisible: false
    property int colorR: 255
    property int colorG: 255
    property int colorB: 255
    property int colorA: 255
    property string colorHex: ""
    property string colorPreview: "#ffffffff"
    property string colorError: ""
    property bool colorClearVisible: false

    // Emitted when the hide animation finishes and the card is fully off-screen.
    signal dismissed()
    // Emitted when one of the optional action buttons is clicked.
    signal choiceClicked(int index)
    // Emitted when the Close button is clicked.
    signal closeRequested()
    signal inputEdited(string text)
    signal choiceSearchEdited(string text)
    signal choicePicked(int index)
    signal colorChannelEdited(int channel, int value)
    signal colorHexEdited(string text)
    signal colorClearRequested()

    onIsOpenChanged: {
        // If the card is already fully hidden (isOpen toggled open then closed
        // before the slide could start), no y animation runs, so report the
        // dismissal directly instead of waiting for an onYChanged that never
        // comes.
        if (!isOpen && card.y >= root.height)
            root.dismissed()
    }

    onContentItemChanged: {
        if (contentItem) {
            contentItem.parent = contentHost
            contentItem.width = Qt.binding(function() { return contentHost.width })
            contentItem.height = Qt.binding(function() { return contentHost.height })
        }
    }

    // Called by Python: assigning null from QML stores a real JS null, while
    // QObject.setProperty("contentItem", None) stores undefined for this var.
    function clearContentItem() {
        root.contentItem = null
    }

    Shortcut {
        sequence: "Escape"
        enabled: root.isOpen && root.closable
        onActivated: {
            root.isOpen = false
            root.closeRequested()
        }
    }

    component ChannelSlider: RowLayout {
        id: channel
        property string label
        property int channelValue
        property int channelIndex
        signal moved(int value)

        Layout.fillWidth: true
        spacing: 10

        onChannelValueChanged: {
            if (!channelSlider.pressed)
                channelSlider.value = channel.channelValue
        }

        Text {
            text: channel.label
            color: themePalette.muted
            font.pixelSize: 13
            Layout.preferredWidth: 76
            elide: Text.ElideRight
        }
        Slider {
            id: channelSlider
            Layout.fillWidth: true
            from: 0
            to: 255
            stepSize: 1
            value: channel.channelValue
            onMoved: channel.moved(Math.round(value))
        }
        Text {
            text: Math.round(channel.channelValue)
            color: themePalette.text
            font.pixelSize: 13
            Layout.preferredWidth: 32
            horizontalAlignment: Text.AlignRight
        }
    }

    // Dimmed backdrop: blocks clicks on the interface behind the card.
    Rectangle {
        id: dim
        anchors.fill: parent
        color: "#000000"
        opacity: root.isOpen ? 0.55 : 0
        visible: opacity > 0

        Behavior on opacity {
            NumberAnimation { duration: 180 }
        }

        MouseArea {
            anchors.fill: parent
            hoverEnabled: true
            acceptedButtons: Qt.AllButtons
            onClicked: {}
            onPressed: {}
            onReleased: {}
            onWheel: {}
        }
    }

    Rectangle {
        id: card
        width: Math.round(parent.width * 0.75)
        // Content that asks for it (fitHeight, e.g. the apply summary) sizes
        // the card to its own height instead of the fixed 75%; other content
        // keeps the full-height sheet it expects. +80 covers the card's own
        // margins (20 top/bottom), header row and spacing.
        readonly property bool fitToContent: root.hasContent
            && root.contentItem.fitHeight === true
        height: fitToContent
            ? Math.min(Math.round(parent.height * 0.75),
                       Math.round(root.contentItem.implicitHeight) + 80)
            : Math.round(parent.height * 0.75)
        clip: true
        color: themePalette.card
        border.color: themePalette.border
        radius: 16

        // Explicit centering (anchors + explicit y fight each other).
        x: parent.width / 2 - card.width / 2
        y: root.isOpen ? parent.height - card.height : parent.height

        Behavior on y {
            NumberAnimation { duration: 260; easing.type: Easing.OutCubic }
        }

        onYChanged: {
            // Hide animation finished: card is back below the window.
            if (!root.isOpen && y >= parent.height) {
                root.dismissed()
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 20
            spacing: 12

            RowLayout {
                Layout.fillWidth: true

                Text {
                    text: root.title
                    color: themePalette.text
                    font.pixelSize: 17
                    font.weight: Font.DemiBold
                    elide: Text.ElideRight
                    Layout.fillWidth: true
                }
                Button {
                    id: closeButton
                    objectName: "bottomCardClose"
                    visible: root.closable
                    text: qsTr("Close")
                    background: Rectangle {
                        color: themePalette.chip
                        radius: 14
                        implicitWidth: closeLabel.implicitWidth + 24
                        implicitHeight: 28
                    }
                    contentItem: Text {
                        id: closeLabel
                        text: closeButton.text
                        color: themePalette.text
                        font.pixelSize: 13
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                    }
                    onClicked: {
                        root.isOpen = false
                        root.closeRequested()
                    }
                }
            }

            Item {
                Layout.fillWidth: true
                Layout.fillHeight: true

                // ---- custom content (embedded view) ----------------------
                Item {
                    id: contentHost
                    anchors.fill: parent
                    visible: root.hasContent
                }

                // ---- text field / colour editor --------------------------
                ColumnLayout {
                    anchors.centerIn: parent
                    width: Math.min(parent.width, 480)
                    spacing: 12
                    visible: !root.choiceVisible && !root.hasContent

                    Text {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: root.placeholder
                        color: themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }

                    TextField {
                        id: cardInput
                        visible: root.inputVisible
                        Layout.fillWidth: true
                        Layout.preferredHeight: 42
                        text: root.inputText
                        placeholderText: root.inputPlaceholder
                        placeholderTextColor: themePalette.muted
                        maximumLength: root.inputMaxLength > 0
                                       ? root.inputMaxLength : 32767
                        color: themePalette.text
                        font.pixelSize: 14
                        selectByMouse: true
                        echoMode: root.inputPassword
                                  ? TextInput.Password : TextInput.Normal
                        background: Rectangle {
                            radius: 10
                            color: themePalette.input
                            border.width: 1
                            border.color: cardInput.activeFocus
                                          ? themePalette.accent : themePalette.border
                        }
                        onTextChanged: root.inputText = text
                        onTextEdited: root.inputEdited(text)
                        onVisibleChanged: {
                            if (visible) {
                                text = root.inputText
                                forceActiveFocus()
                                selectAll()
                            }
                        }
                        Keys.onReturnPressed: {
                            if (root.confirmEnabled && root.buttons.length > 0)
                                root.choiceClicked(0)
                        }
                    }

                    Text {
                        Layout.fillWidth: true
                        visible: root.inputVisible && text.length > 0
                        text: root.inputHint
                        color: themePalette.muted
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }

                    RowLayout {
                        visible: root.colorVisible
                        Layout.fillWidth: true
                        spacing: 14

                        Rectangle {
                            objectName: "colorPreview"
                            Layout.preferredWidth: 56
                            Layout.preferredHeight: 56
                            radius: 12
                            color: root.colorPreview
                            border.width: 1
                            border.color: themePalette.border
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Text {
                                text: qsTr("Hex")
                                color: themePalette.muted
                                font.pixelSize: 12
                            }
                            TextField {
                                id: hexField
                                Layout.fillWidth: true
                                Layout.preferredHeight: 36
                                text: root.colorHex
                                color: themePalette.text
                                font.pixelSize: 13
                                selectByMouse: true
                                onEditingFinished: root.colorHexEdited(text)
                                background: Rectangle {
                                    color: themePalette.input
                                    radius: 8
                                    border.width: 1
                                    border.color: themePalette.border
                                }
                            }
                        }
                    }

                    ChannelSlider {
                        visible: root.colorVisible
                        Layout.fillWidth: true
                        label: qsTr("Red")
                        channelIndex: 0
                        channelValue: root.colorR
                        onMoved: (value) => root.colorChannelEdited(0, value)
                    }
                    ChannelSlider {
                        visible: root.colorVisible
                        Layout.fillWidth: true
                        label: qsTr("Green")
                        channelIndex: 1
                        channelValue: root.colorG
                        onMoved: (value) => root.colorChannelEdited(1, value)
                    }
                    ChannelSlider {
                        visible: root.colorVisible
                        Layout.fillWidth: true
                        label: qsTr("Blue")
                        channelIndex: 2
                        channelValue: root.colorB
                        onMoved: (value) => root.colorChannelEdited(2, value)
                    }
                    ChannelSlider {
                        visible: root.colorVisible
                        Layout.fillWidth: true
                        label: qsTr("Alpha")
                        channelIndex: 3
                        channelValue: root.colorA
                        onMoved: (value) => root.colorChannelEdited(3, value)
                    }

                    Text {
                        Layout.fillWidth: true
                        visible: root.colorVisible && text.length > 0
                        text: root.colorError
                        color: themePalette.error
                        font.pixelSize: 12
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }

                    Rectangle {
                        visible: root.colorVisible && root.colorClearVisible
                        Layout.alignment: Qt.AlignHCenter
                        width: clearLabel.implicitWidth + 28
                        height: 32
                        radius: 10
                        color: clearHover.containsMouse
                               ? themePalette.surfaceHover : themePalette.chip

                        Text {
                            id: clearLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 16)
                            horizontalAlignment: Text.AlignHCenter
                            elide: Text.ElideRight
                            text: qsTr("Clear")
                            color: themePalette.text
                            font.pixelSize: 13
                            font.weight: Font.DemiBold
                        }
                        MouseArea {
                            id: clearHover
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.colorClearRequested()
                        }
                    }
                }

                // ---- searchable choice list ------------------------------
                ColumnLayout {
                    anchors.fill: parent
                    spacing: 10
                    visible: root.choiceVisible && !root.hasContent

                    Text {
                        Layout.fillWidth: true
                        visible: text.length > 0
                        text: root.placeholder
                        color: themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                        horizontalAlignment: Text.AlignHCenter
                    }

                    TextField {
                        id: choiceSearch
                        visible: root.choiceSearchable
                        Layout.fillWidth: true
                        Layout.preferredHeight: 38
                        text: root.choiceQuery
                        placeholderText: root.choiceSearchPlaceholder
                        placeholderTextColor: themePalette.muted
                        color: themePalette.text
                        font.pixelSize: 14
                        selectByMouse: true
                        onTextEdited: root.choiceSearchEdited(text)
                        onAccepted: {
                            if (root.confirmEnabled && root.buttons.length > 0)
                                root.choiceClicked(0)
                        }
                        background: Rectangle {
                            color: themePalette.input
                            radius: 10
                            border.width: 1
                            border.color: choiceSearch.activeFocus
                                          ? themePalette.accent : themePalette.border
                        }
                    }

                    ListView {
                        id: choiceList
                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        clip: true
                        spacing: 2
                        model: root.choiceRows
                        boundsBehavior: Flickable.StopAtBounds

                        ScrollBar.vertical: AppScrollBar {}

                        SmoothWheel { flickable: choiceList }

                        delegate: Rectangle {
                            id: choiceRow
                            required property var modelData

                            width: choiceList.width
                            height: 38
                            radius: 8
                            color: modelData.selected
                                   ? themePalette.chip
                                   : (rowHover.containsMouse
                                      ? themePalette.surfaceHover : "transparent")

                            Text {
                                anchors.left: parent.left
                                anchors.right: parent.right
                                anchors.verticalCenter: parent.verticalCenter
                                anchors.leftMargin: 10
                                anchors.rightMargin: 10
                                text: choiceRow.modelData.label
                                color: choiceRow.modelData.selected
                                       ? themePalette.accent : themePalette.text
                                font.pixelSize: 13
                                elide: Text.ElideRight
                            }

                            MouseArea {
                                id: rowHover
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.choicePicked(choiceRow.modelData.index)
                            }
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                visible: root.buttons.length > 0 && !root.hasContent
                spacing: 10

                Repeater {
                    model: root.buttons

                    delegate: Rectangle {
                        id: cardButton

                        required property var modelData
                        required property int index

                        readonly property bool primary: !!modelData.primary
                        readonly property bool buttonEnabled:
                            !(primary && !root.confirmEnabled)

                        Layout.fillWidth: true
                        Layout.fillHeight: true
                        Layout.minimumHeight: 44
                        Layout.preferredHeight: Math.max(44, cardButtonLabel.implicitHeight + 18)
                        radius: 14
                        enabled: buttonEnabled
                        opacity: buttonEnabled ? 1.0 : 0.45
                        color: {
                            if (primary)
                                return buttonHover.containsMouse
                                       ? themePalette.accentHover : themePalette.accent
                            if (modelData.danger)
                                return buttonHover.containsMouse
                                       ? themePalette.error : themePalette.card
                            return buttonHover.containsMouse
                                   ? themePalette.surfaceHover : themePalette.card
                        }
                        border.width: primary ? 0 : 1
                        border.color: themePalette.border

                        Text {
                            id: cardButtonLabel
                            anchors.centerIn: parent
                            width: Math.max(0, parent.width - 20)
                            horizontalAlignment: Text.AlignHCenter
                            wrapMode: Text.WordWrap
                            maximumLineCount: 2
                            text: cardButton.modelData.label
                            color: cardButton.primary
                                   ? themePalette.onAccent
                                   : cardButton.modelData.danger
                                     ? themePalette.error : themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }

                        MouseArea {
                            id: buttonHover
                            anchors.fill: parent
                            enabled: cardButton.buttonEnabled
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.choiceClicked(cardButton.index)
                        }
                    }
                }
            }
        }

        // Square off the bottom corners: the card sits on the window edge.
        Rectangle {
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.bottom: parent.bottom
            height: card.radius + 1
            color: themePalette.card

            Rectangle {
                anchors.left: parent.left
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: 1
                color: themePalette.border
            }
            Rectangle {
                anchors.right: parent.right
                anchors.top: parent.top
                anchors.bottom: parent.bottom
                width: 1
                color: themePalette.border
            }
            Rectangle {
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                height: 1
                color: themePalette.border
            }
        }
    }
}
