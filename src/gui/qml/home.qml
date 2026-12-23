// Home page shell. The feature tiles and compact rows are drawn by
// home_cards.qml; child pages (cards, progress, Find My, result, support,
// device preview/details) are QML items mounted into their slots from
// src/gui/ios/home.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    property int topInset: 0
    property int bottomInset: 96
    property string applyText: "Apply Changes"
    property string restoreText: "Restore Changes"
    property bool restoreVisible: false
    property bool operationStatusVisible: false
    property string operationStatusText: "Restore Status"
    property string connectionText: ""
    property bool connectionVisible: false
    property string processStatusText: ""
    property bool processStatusVisible: false
    property color processStatusColor: themePalette.accent
    property string presetSubtitle: ""
    property string statusText: ""
    property bool statusVisible: false
    property string deviceNameText: ""
    property string deviceSoftwareText: ""
    property string deviceConnectionText: ""
    property bool deviceConnectionVisible: false
    property string updateText: ""
    property bool updateInfoVisible: false

    signal applyClicked()
    signal restoreClicked()
    signal operationStatusClicked()
    signal statusLinkActivated()

    Flickable {
        id: scroll
        objectName: "homeFlickable"
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.height
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}

        Column {
            id: column
            width: scroll.width
            leftPadding: 16
            rightPadding: 16
            readonly property real contentWidth: width - leftPadding - rightPadding
            topPadding: 6 + root.topInset
            bottomPadding: root.bottomInset
            spacing: 12

            Item {
                id: linksRow
                objectName: "linksRow"
                width: column.contentWidth
                height: 0
            }

            Item {
                id: cardsSlot
                objectName: "cardsSlot"
                width: column.contentWidth
                height: 0
            }

            Column {
                id: actionsRow
                width: column.contentWidth
                spacing: 8

                LiquidAction {
                    id: applyButton
                    objectName: "applyButton"
                    label: root.applyText
                    iconPath: ":/icon/check-circle.svg"
                    width: column.contentWidth
                    height: 48
                    onClicked: root.applyClicked()
                }

                LiquidAction {
                    id: restoreButton
                    objectName: "restoreButton"
                    label: root.restoreText
                    iconPath: ":/icon/arrow-clockwise.svg"
                    danger: true
                    visible: root.restoreVisible
                    width: column.contentWidth
                    height: 40
                    onClicked: root.restoreClicked()
                }
            }

            Item {
                id: progressSlot
                objectName: "progressSlot"
                width: column.contentWidth
                height: 0
            }

            Rectangle {
                id: operationStatusButton
                objectName: "operationStatusButton"
                visible: root.operationStatusVisible
                width: column.contentWidth
                height: visible ? 44 : 0
                radius: 14
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.centerIn: parent
                    text: root.operationStatusText
                    color: themePalette.text
                    font.pixelSize: 14
                    font.weight: Font.DemiBold
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.operationStatusClicked()
                }
            }

            Item {
                id: findMySlot
                objectName: "findMySlot"
                width: column.contentWidth
                height: 0
            }

            Text {
                id: processStatus
                width: column.contentWidth
                visible: root.processStatusVisible
                text: root.processStatusText
                color: root.processStatusColor
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                font.pixelSize: 14
                font.weight: Font.DemiBold
            }

            Item {
                id: resultSlot
                objectName: "resultSlot"
                width: column.contentWidth
                height: 0
            }

            Item {
                id: supportSlot
                objectName: "supportSlot"
                width: column.contentWidth
                height: 0
            }

            // Hidden strip: keeps the device preview/details pages alive. They
            // still feed the restore drawer, the device-info cache and the
            // peek snapshot, exactly like the hidden device area did before.
            Item {
                visible: false
                width: 1
                height: 1

                Item {
                    id: devicePreviewSlot
                    objectName: "devicePreviewSlot"
                    width: 180
                    height: 320
                }

                Item {
                    id: pickerPreviewSlot
                    objectName: "pickerPreviewSlot"
                    width: 180
                    height: 320
                }

                Item {
                    id: deviceDetailsSlot
                    objectName: "deviceDetailsSlot"
                    width: 300
                    height: 120
                }

                Item {
                    id: pickerDetailsSlot
                    objectName: "pickerDetailsSlot"
                    width: 300
                    height: 120
                }

                Item {
                    id: linksSlot
                    objectName: "linksSlot"
                    width: 300
                    height: 170
                }
            }

            Text {
                id: connectionNotice
                width: column.contentWidth
                visible: root.connectionVisible
                text: root.connectionText
                color: themePalette.muted
                wrapMode: Text.WordWrap
                font.pixelSize: 13
            }

            Text {
                id: statusLabel
                width: column.contentWidth
                visible: root.statusVisible
                text: root.statusText
                textFormat: Text.RichText
                wrapMode: Text.NoWrap
                color: themePalette.text
                font.pixelSize: 13
                font.weight: Font.DemiBold

                MouseArea {
                    anchors.fill: parent
                    onClicked: root.statusLinkActivated()
                }
            }
        }
    }
}
