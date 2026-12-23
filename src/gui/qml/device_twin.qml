// Digital twin drawing. The canvas paints a TwinScene (Python) inside a
// QQuickPaintedItem; twinScene comes from src/gui/ios/device_twin.py.

import QtQuick
import GoldenNugget 1.0

Item {
    id: root

    TwinCanvas {
        id: canvas
        objectName: "twinCanvas"
        anchors.fill: parent
        controller: twinScene
    }
}
