// First-open loading screen of a reserved page slot.
// Hosted by PageLoadingSlot in src/gui/main_window.py; themePalette is shared.

import QtQuick

Item {
    id: root

    property string loadingText: ""
    property bool reduceMotion: false
    property int introOffset: 0

    function playIntro() {
        if (reduceMotion) {
            root.introOffset = 0
            return
        }
        root.introOffset = 16
        intro.start()
    }

    // The loading body slides up while settling in; the spinner is the only
    // continuously animated part.
    Column {
        id: body
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.verticalCenter: parent.verticalCenter
        anchors.verticalCenterOffset: -30 + root.introOffset
        spacing: 10

        Item {
            id: spinner
            width: 26
            height: 26
            anchors.horizontalCenter: parent.horizontalCenter

            Canvas {
                anchors.fill: parent
                onPaint: {
                    const ctx = getContext("2d")
                    ctx.reset()
                    ctx.strokeStyle = themePalette.accent
                    ctx.lineWidth = 2.5
                    ctx.lineCap = "round"
                    ctx.beginPath()
                    ctx.arc(width / 2, height / 2, width / 2 - 4,
                            0, Math.PI * 300 / 180)
                    ctx.stroke()
                }
                RotationAnimator on rotation {
                    from: 0
                    to: 360
                    duration: 960
                    loops: Animation.Infinite
                    running: !root.reduceMotion
                }
            }
        }

        Text {
            anchors.horizontalCenter: parent.horizontalCenter
            text: root.loadingText
            color: themePalette.text
            font.pixelSize: 13
        }
    }

    NumberAnimation {
        id: intro
        target: root
        property: "introOffset"
        from: 16
        to: 0
        duration: 280
        easing.type: Easing.OutCubic
    }
}
