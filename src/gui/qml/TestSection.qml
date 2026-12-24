import QtQuick
import QtQuick.Layouts
import QtQuick.Controls

// One labeled group of test buttons inside the test menu.
Column {
    id: root
    property string title: ""
    property var buttons: []

    spacing: 8

    Text {
        text: root.title
        color: themePalette.muted
        font.pixelSize: 12
        font.weight: Font.DemiBold
    }

    Flow {
        id: flow
        width: parent.width
        spacing: 8

        Repeater {
            model: root.buttons
            delegate: Button {
                text: modelData.text
                width: Math.min(240, Math.max(120, flow.width / 2 - 8))
                height: 40
                onClicked: modelData.onClicked()
            }
        }
    }
}
