import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// Test menu shown instead of the Device Picker when running with --test-mode.
// Grouped test buttons: UI checks, device actions, navigation probes, dialogs.
// Action closures look the controller up on click (root.controller), so they
// keep working when Python installs the controller after the item is created.
Item {
    id: root
    objectName: "testMenuRoot"

    property var controller

    Rectangle {
        anchors.fill: parent
        color: themePalette.bg
        opacity: 0.96
    }

    Column {
        anchors.fill: parent
        anchors.margins: 24
        anchors.topMargin: 48
        spacing: 16

        Text {
            text: qsTr("Test menu")
            color: themePalette.text
            font.pixelSize: 20
            font.weight: Font.DemiBold
        }

        // ---------- UI checks ----------
        TestSection {
            width: parent.width
            title: qsTr("UI checks")
            buttons: [
                { text: qsTr("Show bottom card"), onClicked: function() { root.controller.showBottomCard() } },
                { text: qsTr("Hide bottom card"), onClicked: function() { root.controller.hideBottomCard() } },
            ]
        }

        // ---------- Device ----------
        TestSection {
            width: parent.width
            title: qsTr("Device")
            buttons: [
                { text: qsTr("Rescan devices"), onClicked: function() { root.controller.rescanDevices() } },
                { text: qsTr("Switch to mock device 1"), onClicked: function() { root.controller.switchDevice(0) } },
                { text: qsTr("Switch to mock device 2"), onClicked: function() { root.controller.switchDevice(1) } },
            ]
        }

        // ---------- Navigation ----------
        TestSection {
            width: parent.width
            title: qsTr("Navigation")
            buttons: [
                { text: qsTr("Open Tweaks page"), onClicked: function() { root.controller.navTo(1) } },
                { text: qsTr("Open Settings page"), onClicked: function() { root.controller.navTo(4) } },
                { text: qsTr("Open Apply page"), onClicked: function() { root.controller.navTo(6) } },
            ]
        }

        // ---------- Dialogs ----------
        TestSection {
            width: parent.width
            title: qsTr("Dialogs")
            buttons: [
                { text: qsTr("Show confirmation"), onClicked: function() { root.controller.showConfirmation() } },
                { text: qsTr("Trigger test crash"), onClicked: function() { root.controller.triggerCrash() } },
            ]
        }
    }
}
