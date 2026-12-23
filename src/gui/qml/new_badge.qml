// "NEW" pill for controls added within the last three days.

import QtQuick

Rectangle {
    id: root
    color: "#c62828"
    radius: 5

    Text {
        anchors.centerIn: parent
        text: "NEW"
        color: "white"
        font.pixelSize: 10
        font.weight: Font.Bold
        font.letterSpacing: 0.4
    }
}
