// App-drawn window frame: caption buttons, window name, version and the
// drag strip across the top edge.
//
// chromeController comes from src/gui/window_chrome.py. The view only draws
// and reports pointer gestures: moving/resizing the window, the rounded-corner
// mask and the zoom toggle stay in Python (they talk to the window itself).

import QtQuick

Item {
    id: root

    readonly property bool compact: chromeController.compact
    readonly property bool flat: chromeController.flat

    // The frosted band across the top: the blurred read of the page is drawn
    // underneath this scene by src/gui/window_chrome.py (a widget grab is
    // something QML cannot sample), so this only lays the translucent tint on
    // top. It is the drag surface and swallows every press so the page behind
    // it is never clickable through it; while the shared header names the
    // page the band stands down and the overlay shrinks to the caption
    // buttons alone.
    Rectangle {
        id: strip
        anchors.fill: parent
        visible: !root.compact && !chromeController.headerNamesPage
        color: themePalette.bg
        opacity: 0.62
    }

    Rectangle {
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        height: 1
        visible: strip.visible
        color: themePalette.divider
        opacity: 0.65
    }

    MouseArea {
        id: dragArea
        anchors.fill: parent
        enabled: !root.compact
        acceptedButtons: Qt.LeftButton
        onPressed: (mouse) => chromeController.press(mouse.x, mouse.y)
        onPositionChanged: (mouse) => chromeController.drag(mouse.x, mouse.y)
        onReleased: chromeController.release()
        onDoubleClicked: (mouse) => chromeController.doubleClick(mouse.x, mouse.y)
        onWheel: (wheel) => wheel.accepted = true
    }

    // ---- caption buttons -------------------------------------------------

    // macOS traffic lights, top-left.
    Row {
        id: macControls
        visible: !root.flat
        z: 2
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.leftMargin: root.compact ? 0 : 12
        anchors.topMargin: root.compact ? 0 : 6
        spacing: chromeController.buttonGap

        CaptionButton {
            mac: true
            glyph: "close"
            circleColor: chromeController.closeColor
            onActivated: chromeController.closeWindow()
        }
        CaptionButton {
            mac: true
            glyph: "minimize"
            circleColor: chromeController.minimizeColor
            onActivated: chromeController.minimizeWindow()
        }
        CaptionButton {
            mac: true
            glyph: "zoom"
            circleColor: chromeController.zoomColor
            onActivated: chromeController.zoomWindow()
        }
    }

    // Windows / Linux caption buttons, top-right (close last).
    Row {
        id: flatControls
        visible: root.flat
        z: 2
        anchors.right: parent.right
        anchors.top: parent.top
        anchors.rightMargin: root.compact ? 0 : chromeController.edgeInset
        anchors.topMargin: root.compact ? 0 : chromeController.edgeInset

        CaptionButton {
            glyph: "minimize"
            onActivated: chromeController.minimizeWindow()
        }
        CaptionButton {
            glyph: "zoom"
            onActivated: chromeController.zoomWindow()
        }
        CaptionButton {
            glyph: "close"
            onActivated: chromeController.closeWindow()
        }
    }

    // ---- window name, version, bug reporter ------------------------------

    Text {
        id: titleLabel
        z: 1
        visible: !root.compact && !chromeController.headerNamesPage
                 && text.length > 0
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.flat
           ? chromeController.edgeInset
             + Math.round((chromeController.flatButtonHeight - height) / 2)
           : 6 + Math.round((chromeController.buttonSize - height) / 2)
        text: chromeController.windowTitle
        color: themePalette.text
        font.pixelSize: 13
        font.weight: Font.DemiBold
    }

    Text {
        id: versionLabel
        z: 1
        visible: !root.compact && !chromeController.headerNamesPage
        text: chromeController.versionText
        color: themePalette.muted
        font.pixelSize: 11
        x: root.flat
           ? 16
           : parent.width - width - 16
        y: root.flat
           ? chromeController.edgeInset
             + Math.round((chromeController.flatButtonHeight - height) / 2)
           : 6 + Math.round((chromeController.buttonSize - height) / 2)
    }

    Rectangle {
        id: bugButton
        z: 3
        visible: versionLabel.visible && chromeController.bugIcon.length > 0
        width: 20
        height: 20
        radius: 4
        color: bugArea.containsMouse ? themePalette.surfaceHover : "transparent"
        x: root.flat
           ? versionLabel.x + versionLabel.width + 8
           : versionLabel.x - 8 - width
        y: versionLabel.y + Math.round((versionLabel.height - height) / 2)

        Image {
            anchors.centerIn: parent
            source: chromeController.bugIcon
            sourceSize.width: 18
            sourceSize.height: 18
            fillMode: Image.PreserveAspectFit
        }

        MouseArea {
            id: bugArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: chromeController.openBugReport()
        }
    }

    // ---- one caption button ----------------------------------------------

    component CaptionButton: Rectangle {
        id: button

        property bool mac: false
        property string glyph: "close"
        property color circleColor: "transparent"
        signal activated()

        width: mac ? chromeController.buttonSize : chromeController.flatButtonWidth
        height: mac ? chromeController.buttonSize : chromeController.flatButtonHeight
        radius: mac ? width / 2 : 0
        color: {
            if (mac) {
                if (!chromeController.active)
                    return chromeController.inactiveColor
                return area.containsMouse ? Qt.lighter(circleColor, 1.18) : circleColor
            }
            if (area.containsMouse)
                return glyph === "close" ? chromeController.closeHoverColor
                                         : themePalette.surfaceHover
            return "transparent"
        }

        MouseArea {
            id: area
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.ArrowCursor
            onClicked: button.activated()
        }

        Item {
            id: ink
            anchors.centerIn: parent
            width: 10
            height: 10
            opacity: button.mac
                     ? (area.containsMouse && chromeController.active ? 1 : 0)
                     : (chromeController.active ? 1 : 0.35)

            readonly property color pen: {
                if (button.mac)
                    return "#00000099"
                if (button.glyph === "close" && area.containsMouse)
                    return "#ffffff"
                return themePalette.text
            }

            // close: an X
            Rectangle {
                visible: button.glyph === "close"
                anchors.centerIn: parent
                width: 10
                height: 1.2
                color: ink.pen
                rotation: 45
            }
            Rectangle {
                visible: button.glyph === "close"
                anchors.centerIn: parent
                width: 10
                height: 1.2
                color: ink.pen
                rotation: -45
            }

            // minimize: one low line
            Rectangle {
                visible: button.glyph === "minimize"
                anchors.horizontalCenter: parent.horizontalCenter
                y: button.mac ? 5 : 7
                width: 10
                height: 1.2
                color: ink.pen
            }

            // zoom: a square outline (flat) or a plus (mac)
            Rectangle {
                visible: button.glyph === "zoom" && !button.mac
                anchors.fill: parent
                color: "transparent"
                border.width: 1
                border.color: ink.pen
            }
            Rectangle {
                visible: button.glyph === "zoom" && button.mac
                anchors.centerIn: parent
                width: 10
                height: 1.2
                color: ink.pen
            }
            Rectangle {
                visible: button.glyph === "zoom" && button.mac
                anchors.centerIn: parent
                width: 1.2
                height: 10
                color: ink.pen
            }
        }
    }
}
