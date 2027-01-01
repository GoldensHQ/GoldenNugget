import QtQuick 2.15
import QtQuick.Controls 2.15
import QtQuick.Layouts 1.15

Rectangle {
    id: root
    color: themeBgElevated

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: content.implicitHeight + 32 + bottomInset
        clip: true
        boundsBehavior: Flickable.StopAtBounds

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
            spacing: 12

            Text {
                text: qsTr("Install GoldenNugget Mobile on the connected iPhone and export the pairing file into it. Connect and unlock the iPhone first — the first run may show the Trust dialog on the phone.")
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }

            // Section 1: App install
            Rectangle {
                id: installCard
                Layout.fillWidth: true
                height: installRow.implicitHeight + 24
                radius: 14
                color: installHover.hovered ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                RowLayout {
                    id: installRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 12
                    spacing: 8

                    Rectangle {
                        Layout.preferredWidth: 40
                        Layout.preferredHeight: 40
                        radius: 10
                        color: themePalette.accent

                        Text {
                            anchors.centerIn: parent
                            text: "\u2193"
                            color: themePalette.onAccent
                            font.pixelSize: 20
                            font.bold: true
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Text {
                            text: qsTr("App — install")
                            color: themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: qsTr("Download the latest release or install from a local .ipa")
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                }

                MouseArea {
                    id: installHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    enabled: !controller.busy
                    onClicked: controller.downloadDirect()
                }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                Rectangle {
                    Layout.fillWidth: true
                    height: 40
                    radius: 12
                    color: controller.busy ? themePalette.track : themePalette.accent
                    opacity: controller.busy ? 0.5 : 1.0

                    Text {
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: qsTr("Download && Install")
                        color: themePalette.onAccent
                        font.pixelSize: 13
                        font.bold: true
                    }

                    MouseArea {
                        anchors.fill: parent
                        enabled: !controller.busy
                        cursorShape: Qt.PointingHandCursor
                        onClicked: controller.downloadDirect()
                    }
                }

                Rectangle {
                    Layout.fillWidth: true
                    height: 40
                    radius: 12
                    color: themePalette.card
                    border.width: 1
                    border.color: themePalette.border

                    Text {
                        anchors.centerIn: parent
                        width: Math.max(0, parent.width - 16)
                        horizontalAlignment: Text.AlignHCenter
                        elide: Text.ElideRight
                        text: qsTr("Install from .ipa File\u2026")
                        color: themePalette.text
                        font.pixelSize: 13
                        font.bold: true
                    }

                    MouseArea {
                        anchors.fill: parent
                        enabled: !controller.busy
                        cursorShape: Qt.PointingHandCursor
                        onClicked: controller.installFromFile()
                    }
                }
            }

            // Section 2: Pairing
            Rectangle {
                id: pairCard
                Layout.fillWidth: true
                height: pairRow.implicitHeight + 24
                radius: 14
                color: pairHover.hovered ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                RowLayout {
                    id: pairRow
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 12
                    spacing: 8

                    Rectangle {
                        Layout.preferredWidth: 40
                        Layout.preferredHeight: 40
                        radius: 10
                        color: themePalette.chip
                        border.width: 1
                        border.color: themePalette.border

                        Text {
                            anchors.centerIn: parent
                            text: "\u2192"
                            color: themePalette.accent
                            font.pixelSize: 20
                            font.bold: true
                        }
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 2

                        Text {
                            text: qsTr("Pairing")
                            color: themePalette.text
                            font.pixelSize: 14
                            font.weight: Font.DemiBold
                        }
                        Text {
                            text: qsTr("Send the remote pairing file to the app")
                            color: themePalette.muted
                            font.pixelSize: 12
                            wrapMode: Text.WordWrap
                            Layout.fillWidth: true
                        }
                    }
                }

                MouseArea {
                    id: pairHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    enabled: !controller.busy
                    onClicked: controller.pairRemote()
                }
            }

            Rectangle {
                Layout.fillWidth: true
                height: 40
                radius: 12
                color: controller.busy ? themePalette.track : themePalette.accent
                opacity: controller.busy ? 0.5 : 1.0

                Text {
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: qsTr("Send Pairing File")
                    color: themePalette.onAccent
                    font.pixelSize: 13
                    font.bold: true
                }

                MouseArea {
                    anchors.fill: parent
                    enabled: !controller.busy
                    cursorShape: Qt.PointingHandCursor
                    onClicked: controller.pairRemote()
                }
            }

            Text {
                text: qsTr("GoldenNugget Mobile reads the pairing file at launch — send it while the app is closed, then reopen it. Pairing takes a few seconds and needs nothing on the phone.")
                color: themePalette.muted
                font.pixelSize: 12
                wrapMode: Text.WordWrap
                Layout.fillWidth: true
            }

            // Status
            Rectangle {
                Layout.fillWidth: true
                Layout.minimumHeight: 60
                radius: 12
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    anchors.fill: parent
                    anchors.margins: 12
                    text: controller.statusText
                    color: themePalette.text
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                    verticalAlignment: Text.AlignTop
                }
            }

        }
    }
}
