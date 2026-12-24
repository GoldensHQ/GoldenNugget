// Passcode theme page.
// Context: passcodeController (theme/options/device/status state), texts,
// themePalette.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    component ActionButton: ActionSurface {
        id: button
        property string label
        property bool primary: false
        property bool enabled: true
        signal clicked()
        implicitHeight: 44
        originalRadius: 12
        opacity: button.enabled ? 1 : 0.45
        color: button.primary ? themePalette.accent : themePalette.card
        border.width: button.primary ? 0 : 1
        border.color: themePalette.border

        Text {
            anchors.centerIn: parent
            text: button.label
            color: button.primary ? themePalette.onAccent : themePalette.text
            font.pixelSize: 14
            font.weight: Font.DemiBold
        }

        MouseArea {
            anchors.fill: parent
            enabled: button.enabled
            cursorShape: Qt.PointingHandCursor
            onClicked: button.clicked()
        }
    }

    component SectionTitle: Text {
        Layout.fillWidth: true
        color: themePalette.text
        font.pixelSize: 17
        font.weight: Font.DemiBold
        wrapMode: Text.WordWrap
    }

    component FieldLabel: Text {
        Layout.fillWidth: true
        color: themePalette.muted
        font.pixelSize: 13
    }

    ScrollView {
        id: scroll
        anchors.fill: parent
        contentWidth: availableWidth
        clip: true
        ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

        ColumnLayout {
            width: scroll.availableWidth
            spacing: 12
            anchors.margins: 18

            Item { Layout.preferredHeight: 6 }

            Text {
                Layout.fillWidth: true
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                text: texts.hint
                color: themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            // ---- Theme -------------------------------------------------
            SectionTitle {
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                text: texts.themeSection
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                implicitHeight: themeColumn.implicitHeight + 28
                radius: themePalette.metrics.card
                color: themePalette.card
                border.width: 1
                border.color: themePalette.border

                ColumnLayout {
                    id: themeColumn
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 14
                    spacing: 6

                    Text {
                        Layout.fillWidth: true
                        text: passcodeController.hasTheme
                              ? passcodeController.themeName
                              : texts.noTheme
                        color: themePalette.text
                        font.pixelSize: 15
                        font.weight: Font.DemiBold
                        wrapMode: Text.WordWrap
                    }

                    Text {
                        Layout.fillWidth: true
                        visible: passcodeController.themeDetail.length > 0
                        text: passcodeController.themeDetail
                        color: themePalette.muted
                        font.pixelSize: 13
                        wrapMode: Text.WordWrap
                    }
                }
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                spacing: 10

                ActionButton {
                    Layout.fillWidth: true
                    label: texts.chooseTheme
                    primary: true
                    onClicked: passcodeController.chooseTheme()
                }

                ActionButton {
                    Layout.preferredWidth: 120
                    label: texts.removeTheme
                    enabled: passcodeController.hasTheme
                    onClicked: passcodeController.removeTheme()
                }
            }

            // ---- Options ----------------------------------------------
            SectionTitle {
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                Layout.topMargin: 8
                text: texts.optionsSection
            }

            ColumnLayout {
                Layout.fillWidth: true
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                spacing: 10

                FieldLabel { text: texts.languageLabel }
                ComboBox {
                    Layout.fillWidth: true
                    model: passcodeController.languages
                    currentIndex: passcodeController.languageIndex
                    onActivated: (index) => passcodeController.setLanguageIndex(index)
                }

                FieldLabel { text: texts.boldLabel }
                ComboBox {
                    Layout.fillWidth: true
                    model: passcodeController.bolds
                    currentIndex: passcodeController.boldIndex
                    onActivated: (index) => passcodeController.setBoldIndex(index)
                }

                FieldLabel { text: texts.targetLabel }
                ComboBox {
                    Layout.fillWidth: true
                    model: passcodeController.targets
                    currentIndex: passcodeController.targetIndex
                    onActivated: (index) => passcodeController.setTargetIndex(index)
                }
            }

            // ---- Write -------------------------------------------------
            SectionTitle {
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                Layout.topMargin: 8
                text: texts.writeSection
            }

            Text {
                Layout.fillWidth: true
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                text: passcodeController.deviceText
                color: passcodeController.deviceIsError
                       ? themePalette.error : themePalette.muted
                font.pixelSize: 13
                wrapMode: Text.WordWrap
            }

            ActionButton {
                Layout.fillWidth: true
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                label: texts.writeButton
                primary: true
                enabled: passcodeController.writeEnabled
                onClicked: passcodeController.writeTheme()
            }

            Rectangle {
                Layout.fillWidth: true
                Layout.leftMargin: 18
                Layout.rightMargin: 18
                visible: passcodeController.statusVisible
                implicitHeight: statusText.implicitHeight + 24
                radius: themePalette.original ? 12 : themePalette.metrics.card
                color: themePalette.card
                border.width: 1
                border.color: passcodeController.statusKind === "error"
                             ? themePalette.error
                             : passcodeController.statusKind === "success"
                               ? themePalette.success
                               : themePalette.border

                Text {
                    id: statusText
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.verticalCenter: parent.verticalCenter
                    anchors.margins: 12
                    text: passcodeController.statusText
                    color: passcodeController.statusKind === "error"
                           ? themePalette.error
                           : passcodeController.statusKind === "success"
                             ? themePalette.success
                             : themePalette.text
                    font.pixelSize: 13
                    wrapMode: Text.WordWrap
                }
            }

            Item { Layout.preferredHeight: 30 }
        }
    }
}
