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
    property bool inputVisible: false
    property bool inputPassword: false
    property string inputText: ""

    // Emitted when the hide animation finishes and the card is fully off-screen.
    signal dismissed()
    // Emitted when one of the optional action buttons is clicked.
    signal choiceClicked(int index)
    // Emitted when the Close button is clicked.
    signal closeRequested()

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
        height: Math.round(parent.height * 0.75)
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
                }
                Item { Layout.fillWidth: true }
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

                ColumnLayout {
                    anchors.centerIn: parent
                    width: Math.min(parent.width, 480)
                    spacing: 14

                    Text {
                        Layout.fillWidth: true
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
                        onVisibleChanged: {
                            if (visible) {
                                text = root.inputText
                                forceActiveFocus()
                            }
                        }
                        Keys.onReturnPressed: {
                            if (root.buttons.length > 0)
                                root.choiceClicked(0)
                        }
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                visible: root.buttons.length > 0
                spacing: 10

                Repeater {
                    model: root.buttons

                    delegate: Rectangle {
                        id: cardButton

                        required property var modelData
                        required property int index

                        Layout.fillWidth: true
                        Layout.preferredHeight: 44
                        radius: 14
                        color: {
                            if (modelData.danger)
                                return buttonHover.containsMouse
                                       ? themePalette.error : themePalette.card
                            return buttonHover.containsMouse
                                   ? themePalette.surfaceHover : themePalette.card
                        }
                        border.width: 1
                        border.color: themePalette.border

                        Text {
                            anchors.centerIn: parent
                            text: cardButton.modelData.label
                            color: cardButton.modelData.danger
                                   ? themePalette.error : themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }

                        MouseArea {
                            id: buttonHover
                            anchors.fill: parent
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
