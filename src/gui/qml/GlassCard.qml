// Liquid Glass card surface: the QML port of the QtWidgets LiquidCard paint
// (awesomeui/liquid/controls.py). It reproduces the translucent tint, the
// top-down sheen, the diagonal rim and the pointer-following specular
// reflection, so the migrated Home cards keep the look the widgets had.
//
// The glass art is inset 2px from the card bounds exactly like LiquidCard's
// paint rect, which also leaves room for the 1px rim stroke.

import QtQuick
import QtQuick.Shapes

Item {
    id: root

    // Radius of the glass surface itself (Home cards used 22).
    property real glassRadius: 22
    // The extra inner edge stroke the Home feature tiles carried.
    property bool insetEdge: false
    // Hover reflection; disabled cards never highlight.
    property bool interactive: true
    // Simple Glass keeps the highlight static and centred (Settings toggle).
    property bool simpleGlass: false
    // Accessibility: motion is skipped when the user asked for reduced motion.
    property bool reduceMotion: false
    property color tint: themePalette.card

    property real hoverAmount: 0
    property real pointerX: 0.5
    property real pointerY: 0.5

    readonly property real highlightX: simpleGlass ? 0.5 : pointerX
    readonly property real highlightY: simpleGlass ? 0.5 : pointerY
    readonly property real highlightRadius: Math.min(220, Math.max(100, width * 0.9))
    readonly property color accentTint: _highlightTint(themePalette.accent)

    Behavior on hoverAmount {
        NumberAnimation {
            duration: root.reduceMotion ? 0 : 260
            easing.type: Easing.OutCubic
        }
    }

    Behavior on pointerX {
        enabled: !root.reduceMotion && !root.simpleGlass
        NumberAnimation { duration: 140; easing.type: Easing.OutCubic }
    }

    Behavior on pointerY {
        enabled: !root.reduceMotion && !root.simpleGlass
        NumberAnimation { duration: 140; easing.type: Easing.OutCubic }
    }

    // The specular tint keeps the accent hue but caps its luma (Rec. 709) at
    // the weight of the shipped blue accent, so light presets do not wash the
    // dark glass out. Mirrors _highlight_tint() in awesomeui/liquid/controls.py.
    function _highlightTint(color) {
        var luma = 0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b
        var cap = 110 / 255
        if (luma <= cap)
            return color
        var factor = cap / luma
        return Qt.rgba(Math.floor(color.r * factor * 255) / 255,
                       Math.floor(color.g * factor * 255) / 255,
                       Math.floor(color.b * factor * 255) / 255)
    }

    // Rounded-rectangle SVG path for the Shape-based layers (ShapePath has no
    // rounded-rect element of its own).
    function _roundedRectPath(w, h, r) {
        r = Math.max(0, Math.min(r, Math.min(w, h) / 2))
        return "M " + r + " 0"
             + " L " + (w - r) + " 0"
             + " A " + r + " " + r + " 0 0 1 " + w + " " + r
             + " L " + w + " " + (h - r)
             + " A " + r + " " + r + " 0 0 1 " + (w - r) + " " + h
             + " L " + r + " " + h
             + " A " + r + " " + r + " 0 0 1 0 " + (h - r)
             + " L 0 " + r
             + " A " + r + " " + r + " 0 0 1 " + r + " 0 Z"
    }

    HoverHandler {
        id: hover
        enabled: root.interactive

        onHoveredChanged: {
            if (!root.interactive) {
                root.hoverAmount = 0
                return
            }
            root.hoverAmount = hovered ? 1 : 0
        }

        onPointChanged: {
            // Only a real hover carries a meaningful position; without this
            // the handler reports (0, 0) and drags the highlight to a corner.
            if (!hovered || !root.interactive || root.simpleGlass)
                return
            var pos = hover.point.position
            if (themePalette.metrics.surface !== "glass") return
            root.pointerX = Math.max(0, Math.min(1, pos.x / Math.max(1, root.width)))
            root.pointerY = Math.max(0, Math.min(1, pos.y / Math.max(1, root.height)))
        }
    }

    onInteractiveChanged: {
        if (!interactive)
            hoverAmount = 0
    }

    Rectangle {
        id: desktopCard
        visible: themePalette.metrics.surface !== "glass"
        anchors.fill: parent
        anchors.margins: 2
        radius: themePalette.metrics.card
        color: hover.hovered && root.interactive ? themePalette.surfaceHover : root.tint
        border.width: themePalette.metrics.outline
        border.color: hover.hovered ? themePalette.accent : themePalette.border
        Behavior on color { ColorAnimation { duration: root.reduceMotion ? 0 : themePalette.metrics.duration } }
        Rectangle {
            width: parent.width
            height: parent.height
            z: -1
            y: 1
            radius: parent.radius
            visible: themePalette.metrics.surface === "raised"
            color: themePalette.divider
        }
    }

    Item {
        id: surface
        visible: themePalette.metrics.surface === "glass"
        anchors.fill: parent
        anchors.margins: 2

        // Frosted tint: bg_secondary at the widget's 195/255 alpha.
        Rectangle {
            anchors.fill: parent
            radius: root.glassRadius
            antialiasing: true
            color: Qt.rgba(root.tint.r, root.tint.g, root.tint.b, 195 / 255)
        }

        // Top-down sheen.
        Rectangle {
            anchors.fill: parent
            radius: root.glassRadius
            antialiasing: true
            gradient: Gradient {
                GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 42 / 255) }
                GradientStop { position: 0.38; color: Qt.rgba(1, 1, 1, 9 / 255) }
                GradientStop { position: 0.65; color: Qt.rgba(1, 1, 1, 2 / 255) }
                GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 18 / 255) }
            }
        }

        // Diagonal rim.
        Shape {
            anchors.fill: parent
            ShapePath {
                fillColor: "transparent"
                strokeWidth: 1
                strokeGradient: LinearGradient {
                    x1: 0
                    y1: 0
                    x2: surface.width
                    y2: surface.height
                    GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 140 / 255) }
                    GradientStop { position: 0.35; color: Qt.rgba(1, 1, 1, 30 / 255) }
                    GradientStop { position: 0.7; color: Qt.rgba(1, 1, 1, 12 / 255) }
                    GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 80 / 255) }
                }
                PathSvg {
                    path: root._roundedRectPath(
                              surface.width, surface.height, root.glassRadius)
                }
            }
        }

        // Pointer-following specular reflection (white core + accent body)
        // and the radial rim that lights up around it.
        //
        // This one layer is a Canvas instead of a Shape: QtQuick.Shapes
        // tessellates a gradient once and does not repaint when a gradient's
        // stops or centre change afterwards, so a declarative radial
        // highlight stayed frozen at its creation values. The Canvas repaints
        // on pointer movement; hover fading rides on ``opacity``, which the
        // scene graph composites without a repaint.
        Canvas {
            id: glow
            anchors.fill: parent
            opacity: root.hoverAmount
            visible: root.interactive
            renderStrategy: Canvas.Immediate

            // onPaint() has no property dependency tracking: every input of
            // the drawing asks for a repaint explicitly.
            property real px: root.highlightX
            property real py: root.highlightY
            property real radius: root.highlightRadius
            property color tint: root.accentTint
            onPxChanged: requestPaint()
            onPyChanged: requestPaint()
            onRadiusChanged: requestPaint()
            onTintChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()

            onPaint: {
                var ctx = getContext("2d")
                var w = width
                var h = height
                var r = root.glassRadius
                ctx.clearRect(0, 0, w, h)
                if (w <= 0 || h <= 0)
                    return
                ctx.save()
                // Card outline: the highlight never spills outside the glass.
                ctx.beginPath()
                ctx.moveTo(r, 0)
                ctx.lineTo(w - r, 0)
                ctx.arcTo(w, 0, w, r, r)
                ctx.lineTo(w, h - r)
                ctx.arcTo(w, h, w - r, h, r)
                ctx.lineTo(r, h)
                ctx.arcTo(0, h, 0, h - r, r)
                ctx.lineTo(0, r)
                ctx.arcTo(0, 0, r, 0, r)
                ctx.closePath()

                var x = px * w
                var y = py * h
                ctx.clip()
                var fill = ctx.createRadialGradient(x, y, 0, x, y, radius)
                fill.addColorStop(0, Qt.rgba(1, 1, 1, 60 / 255))
                fill.addColorStop(0.45, Qt.rgba(tint.r, tint.g, tint.b, 24 / 255))
                fill.addColorStop(1, Qt.rgba(1, 1, 1, 0))
                ctx.fillStyle = fill
                ctx.fillRect(0, 0, w, h)
                ctx.restore()
            }
        }

        Canvas {
            id: glowRim
            anchors.fill: parent
            opacity: root.hoverAmount
            visible: root.interactive
            renderStrategy: Canvas.Immediate

            property real px: root.highlightX
            property real py: root.highlightY
            property real radius: root.highlightRadius
            onPxChanged: requestPaint()
            onPyChanged: requestPaint()
            onRadiusChanged: requestPaint()
            onWidthChanged: requestPaint()
            onHeightChanged: requestPaint()

            onPaint: {
                var ctx = getContext("2d")
                var w = width
                var h = height
                var r = root.glassRadius
                ctx.clearRect(0, 0, w, h)
                if (w <= 0 || h <= 0)
                    return
                ctx.save()
                ctx.beginPath()
                ctx.moveTo(r, 0)
                ctx.lineTo(w - r, 0)
                ctx.arcTo(w, 0, w, r, r)
                ctx.lineTo(w, h - r)
                ctx.arcTo(w, h, w - r, h, r)
                ctx.lineTo(r, h)
                ctx.arcTo(0, h, 0, h - r, r)
                ctx.lineTo(0, r)
                ctx.arcTo(0, 0, r, 0, r)
                ctx.closePath()

                var x = px * w
                var y = py * h
                var rim = ctx.createRadialGradient(x, y, 0, x, y, radius)
                rim.addColorStop(0, Qt.rgba(1, 1, 1, 160 / 255))
                rim.addColorStop(1, Qt.rgba(1, 1, 1, 0))
                ctx.strokeStyle = rim
                ctx.lineWidth = 1.2
                ctx.stroke()
                ctx.restore()
            }
        }

        // Inner edge stroke of the Home feature tiles.
        Item {
            id: inset
            anchors.fill: parent
            anchors.margins: 3
            visible: root.insetEdge

            Shape {
                anchors.fill: parent
                ShapePath {
                    fillColor: "transparent"
                    strokeWidth: 1
                    strokeGradient: LinearGradient {
                        x1: 0
                        y1: 0
                        x2: inset.width
                        y2: inset.height
                        GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 38 / 255) }
                        GradientStop { position: 0.4; color: Qt.rgba(1, 1, 1, 0) }
                        GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 14 / 255) }
                    }
                    PathSvg {
                        path: root._roundedRectPath(
                                  inset.width, inset.height,
                                  Math.max(0, root.glassRadius - 3))
                    }
                }
            }
        }
    }
}
