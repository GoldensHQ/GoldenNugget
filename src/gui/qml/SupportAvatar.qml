// Circular contributor avatar (local image, themed icon or initial).

import QtQuick

Item {
    id: root
    property string kind: "letter"
    property string source: ""
    property string iconPath: ""
    property string iconColor: "#ffffff"
    property string initial: ""
    property color background: "transparent"
    property int diameter: 52

    // An explicit background (the PosterBoard pink) wins; otherwise the
    // initial sits on the usual chip surface so it reads as a round avatar
    // instead of a letter floating on the card.
    readonly property color surface: background.a > 0
        ? background
        : (kind === "letter" ? themePalette.chip : "transparent")

    implicitWidth: diameter
    implicitHeight: diameter

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: root.surface
        clip: true

        Image {
            visible: root.kind === "image" && root.source.length > 0
            anchors.fill: parent
            source: root.kind === "image" ? root.source : ""
            fillMode: Image.PreserveAspectCrop
            sourceSize.width: root.diameter * 2
            sourceSize.height: root.diameter * 2
            // No asynchronous: true here. The source is a Python image
            // provider, and an async request runs on the QQuickPixmapReader
            // thread which needs the GIL the GUI thread holds while it waits
            // for that same request -- a startup deadlock.
        }

        Image {
            visible: root.kind === "icon"
            anchors.centerIn: parent
            width: Math.round(root.diameter * 0.72)
            height: width
            source: root.kind === "icon"
                    ? qmlIcons.url(root.iconPath, root.iconColor, width) : ""
            sourceSize.width: width
            sourceSize.height: height
            fillMode: Image.PreserveAspectFit
        }

        Text {
            visible: root.kind === "letter"
            anchors.centerIn: parent
            width: Math.max(0, parent.width - 16)
            horizontalAlignment: Text.AlignHCenter
            elide: Text.ElideRight
            text: root.initial
            color: themePalette.muted
            font.pixelSize: Math.round(root.diameter * 0.34)
            font.weight: Font.DemiBold
        }
    }
}
