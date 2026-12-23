import QtQuick

// Root scene of the single QML page stack (src/gui/page_stack.py).
//
// The shared header and the dock span the whole window; the page items live
// in a centred column capped at `contentMaxWidth`, exactly like the old
// ios_column widget. Keeping one scene for every page avoids one
// QQuickWidget per page.
Item {
    id: root
    objectName: "pageStackRoot"

    property int contentMaxWidth: 1200

    Column {
        anchors.fill: parent

        Item {
            id: navSlot
            objectName: "navSlot"
            width: parent.width
            height: 0
        }

        Item {
            id: pageHost
            width: parent.width
            height: parent.height - navSlot.height

            Item {
                id: pageContainer
                objectName: "pageContainer"
                width: Math.min(parent.width, root.contentMaxWidth)
                height: parent.height
                anchors.horizontalCenter: parent.horizontalCenter
            }
        }
    }
}
