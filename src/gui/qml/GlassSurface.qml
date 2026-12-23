// Frosted-glass surface for QML panels that float over page content.
// `source` is the page container behind the panel; its pixels are sampled
// under the panel's rect, blurred and masked to the rounded shape.

import QtQuick
import QtQuick.Effects

Item {
    id: glass

    property Item source: null
    property real radius: 24
    property color tint: themePalette.card
    property bool frosted: true
    property real blurAmount: 0.7

    ShaderEffectSource {
        id: backdrop
        anchors.fill: parent
        visible: glass.frosted && glass.source !== null
        live: true
        recursive: true
        sourceItem: glass.source
        sourceRect: {
            if (glass.source === null) {
                return Qt.rect(0, 0, glass.width, glass.height)
            }
            const point = glass.mapToItem(glass.source, 0, 0)
            return Qt.rect(point.x, point.y, glass.width, glass.height)
        }
    }

    Rectangle {
        id: maskSource
        anchors.fill: parent
        radius: glass.radius
        visible: false
        layer.enabled: true
    }

    MultiEffect {
        anchors.fill: parent
        visible: glass.frosted && glass.source !== null
        source: backdrop
        blurEnabled: true
        blur: glass.blurAmount
        blurMax: 48
        saturation: -0.05
        maskEnabled: true
        maskSource: maskSource
    }

    Rectangle {
        anchors.fill: parent
        radius: glass.radius
        color: Qt.rgba(glass.tint.r, glass.tint.g, glass.tint.b,
                       glass.frosted ? 0.55 : 0.92)
        border.width: 1
        border.color: themePalette.border
    }
}
