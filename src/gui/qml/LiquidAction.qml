// Liquid action pill: dark glass with an accent wash, an accent icon and the
// signature edge that bulges toward the pointer. Port of
// LiquidActionButton.paint_home_action from src/gui/liquid/controls.py.

import QtQuick

Item {
    id: root

    property string label: ""
    property string iconPath: ""
    property bool danger: false
    property bool secondary: false
    property bool hoverLocked: false
    signal clicked()

    readonly property color accent: danger ? "#ec748b" : (secondary ? themePalette.muted : themePalette.accent)
    readonly property color cardColor: themePalette.card
    readonly property color textColor: themePalette.text
    readonly property bool hovered: mouse.containsMouse && !hoverLocked && enabled
    // Room around the pill for the hover bulge (up to 32px) to spill outside
    // the button's own rect — the old widget version painted the bulge
    // through a window-level copy raised above the siblings for exactly
    // this. The canvas is oversized by this much on every side; layout and
    // the MouseArea stay on the pill's own rect.
    readonly property real overflow: 40

    implicitHeight: 44
    opacity: enabled ? 1 : 0.4

    property real pointerX: width / 2
    property real pointerY: height / 2
    property real hover: hovered ? 1.0 : 0.0

    Behavior on hover {
        NumberAnimation { duration: 220; easing.type: Easing.OutBack }
    }
    Behavior on pointerX {
        NumberAnimation { duration: 150; easing.type: Easing.OutCubic }
    }
    Behavior on pointerY {
        NumberAnimation { duration: 150; easing.type: Easing.OutCubic }
    }

    Canvas {
        id: canvas
        x: -root.overflow
        y: -root.overflow
        width: root.width + 2 * root.overflow
        height: root.height + 2 * root.overflow

        property real hover: root.hover
        property real pointerX: root.pointerX
        property real pointerY: root.pointerY
        property color accentColor: root.accent
        property color cardColor: root.cardColor
        property bool secondary: root.secondary

        onHoverChanged: requestPaint()
        onPointerXChanged: requestPaint()
        onPointerYChanged: requestPaint()
        onAccentColorChanged: requestPaint()
        onCardColorChanged: requestPaint()
        onSecondaryChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()

        function rgba(color, alpha) {
            return "rgba(" + Math.round(color.r * 255) + ","
                    + Math.round(color.g * 255) + ","
                    + Math.round(color.b * 255) + "," + alpha + ")"
        }

        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, canvas.width, canvas.height)
            const inset = 4 + root.overflow
            const left = inset, top = inset
            const right = width - inset, bottom = height - inset
            const corner = 15
            const hover = canvas.hover
            const px = canvas.pointerX + root.overflow
            const py = canvas.pointerY + root.overflow
            const radius = Math.min(90, Math.max(34, width * 0.18))

            function side(sx, sy, ex, ey, nx, ny) {
                const dx = ex - sx, dy = ey - sy
                const length = Math.hypot(dx, dy)
                if (length <= 0) return
                const ux = dx / length, uy = dy / length
                let center = Math.max(0, Math.min(length,
                    (px - sx) * ux + (py - sy) * uy))
                const reach = Math.min(radius, length / 2)
                center = Math.max(reach, Math.min(length - reach, center))
                if (reach < 1 || hover <= 0) {
                    ctx.lineTo(ex, ey)
                    return
                }
                const distance = Math.abs((px - sx) * nx + (py - sy) * ny)
                const influence = Math.pow(Math.max(0, 1 - distance / 24), 2)
                const bulge = 32 * hover * influence
                const bx = sx + ux * (center - reach)
                const by = sy + uy * (center - reach)
                const qx = sx + ux * center + nx * bulge
                const qy = sy + uy * center + ny * bulge
                const ax = sx + ux * (center + reach)
                const ay = sy + uy * (center + reach)
                const tx = ux * reach * 0.55, ty = uy * reach * 0.55
                ctx.lineTo(bx, by)
                ctx.bezierCurveTo(bx + tx, by + ty, qx - tx, qy - ty, qx, qy)
                ctx.bezierCurveTo(qx + tx, qy + ty, ax - tx, ay - ty, ax, ay)
                ctx.lineTo(ex, ey)
            }

            ctx.beginPath()
            ctx.moveTo(left + corner, top)
            side(left + corner, top, right - corner, top, 0, -1)
            ctx.quadraticCurveTo(right, top, right, top + corner)
            side(right, top + corner, right, bottom - corner, 1, 0)
            ctx.quadraticCurveTo(right, bottom, right - corner, bottom)
            side(right - corner, bottom, left + corner, bottom, 0, 1)
            ctx.quadraticCurveTo(left, bottom, left, bottom - corner)
            side(left, bottom - corner, left, top + corner, -1, 0)
            ctx.quadraticCurveTo(left, top, left + corner, top)
            ctx.closePath()

            ctx.fillStyle = canvas.cardColor
            ctx.fill()

            const accent = canvas.accentColor
            const baseAlpha = canvas.secondary ? 0.05 : 0.12
            const hoverAlpha = canvas.secondary ? 0.10 : 0.12
            ctx.fillStyle = rgba(accent, baseAlpha + hoverAlpha * hover)
            ctx.fill()

            const glow = ctx.createRadialGradient(px, py, 0, px, py, radius)
            glow.addColorStop(0, rgba(accent, 0.45 * hover))
            glow.addColorStop(1, rgba(accent, 0))
            ctx.fillStyle = glow
            ctx.fill()

            const edge = ctx.createRadialGradient(px, py, 0, px, py, radius)
            edge.addColorStop(0, rgba(accent, 0.75 * hover))
            edge.addColorStop(1, "rgba(255,255,255,0.09)")
            ctx.strokeStyle = edge
            ctx.lineWidth = 1.2
            ctx.stroke()
        }
    }

    Row {
        id: content
        anchors.centerIn: parent
        spacing: 7
        scale: 1 + 0.035 * root.hover - (mouse.pressed ? 0.025 : 0)
        y: mouse.pressed ? 1 : 0

        Behavior on scale {
            NumberAnimation { duration: 120; easing.type: Easing.OutCubic }
        }

        Image {
            anchors.verticalCenter: parent.verticalCenter
            visible: root.iconPath.length > 0
            source: root.iconPath.length > 0
                    ? qmlIcons.url(root.iconPath, root.accent, 18) : ""
            sourceSize.width: 18
            sourceSize.height: 18
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            width: Math.min(implicitWidth,
                            Math.max(0, root.width
                                     - (root.iconPath.length > 0 ? 54 : 24)))
            text: root.label
            color: root.textColor
            font.pixelSize: 15
            font.weight: Font.DemiBold
            elide: Text.ElideRight
        }
    }

    MouseArea {
        id: mouse
        anchors.fill: parent
        hoverEnabled: true
        enabled: root.enabled
        cursorShape: Qt.PointingHandCursor
        onPositionChanged: (event) => {
            root.pointerX = event.x
            root.pointerY = event.y
        }
        onEntered: {
            root.pointerX = mouse.mouseX
            root.pointerY = mouse.mouseY
        }
        onClicked: root.clicked()
    }
}
