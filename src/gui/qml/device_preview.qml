// Home-screen preview of the connected device.
// previewController comes from src/gui/ios/device_preview.py.

import QtQuick

Item {
    id: root

    Image {
        anchors.centerIn: parent
        source: previewController.source
        fillMode: Image.PreserveAspectFit
        smooth: true
    }
}
