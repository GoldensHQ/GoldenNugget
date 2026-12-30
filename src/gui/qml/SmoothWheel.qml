// Wheel scrolling with an eased animation instead of an instant jump.
// Usage: SmoothWheel { flickable: list }

import QtQuick

WheelHandler {
    id: handler

    property Flickable flickable: null
    property real step: 2

    // WheelHandler defaults to Mouse only and drops synthesized wheel events.
    // Wayland (and macOS trackpads) report smooth scrolling as synthesized
    // events, so accept both device classes to animate every scroll source.
    acceptedDevices: PointerDevice.Mouse | PointerDevice.TouchPad

    // A Handler has no default property, so the animation is an object
    // property instead of a child.
    property NumberAnimation scroll: NumberAnimation {
        target: handler.flickable
        property: "contentY"
        duration: 160
        easing.type: Easing.OutCubic
    }

    function clamped(value) {
        if (!flickable)
            return 0
        return Math.max(0, Math.min(
            flickable.contentHeight - flickable.height, value))
    }

    onWheel: (event) => {
        if (!flickable)
            return
        const delta = (event.pixelDelta.y !== 0
                       ? event.pixelDelta.y
                       : event.angleDelta.y) * step
        const base = scroll.running ? scroll.to : flickable.contentY
        const target = clamped(base - delta)
        const distance = Math.abs(target - flickable.contentY)
        scroll.stop()
        scroll.from = flickable.contentY
        scroll.to = target
        scroll.duration = Math.min(260, 110 + distance * 0.9)
        scroll.start()
        event.accepted = true
    }
}
