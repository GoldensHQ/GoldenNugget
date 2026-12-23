// Apply / Restore page: one scroll surface for the action cards, the
// restore progress, the Find My warning and the operation result.
// Child cards are QML items mounted into cardsColumn from Python
// (src/gui/ios/apply.py).

import QtQuick
import QtQuick.Controls

Rectangle {
    id: root
    color: themePalette.bg

    property int bottomInset: 0

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: column.height + 32 + root.bottomInset
        clip: true
        boundsBehavior: Flickable.StopAtBounds
        ScrollBar.vertical: ScrollBar {}

        Column {
            id: column
            objectName: "cardsColumn"
            x: 16
            y: 16
            width: flick.width - 32
            spacing: 8
        }
    }
}
