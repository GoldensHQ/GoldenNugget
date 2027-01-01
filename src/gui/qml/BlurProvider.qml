// Blurred backdrop for translucent components, after the window title strip
// (src/gui/window_chrome.py): the content behind the component is grabbed
// scaled DOWN by ``blurFactor`` and stretched back up smoothed — the resample
// IS the blur, no kernel pass per frame. In the widget world the title strip
// grabs the central widget because QML cannot sample the widget stack below
// it; inside one QML scene ShaderEffectSource samples ``source`` the same way
// (``GlassSurface`` and the dock panel are its consumers).
//
// Usage: drop it as the first child of a translucent component, then draw the
// component's own translucent fill and content above it:
//
//     Rectangle {
//         color: Qt.rgba(0.11, 0.11, 0.12, 0.62)
//         BlurProvider {
//             anchors.fill: parent
//             source: root.backdrop   // the page container behind this scene
//             radius: parent.radius
//         }
//         // ...content...
//     }
//
// ``source`` is the item whose pixels flow underneath (the page stack's
// container). While it is null — or ``blurred`` is false — the provider draws
// nothing and the component's own fill stands alone, exactly like the title
// strip before its first grab. ``tint``/``tintOpacity`` lay the title strip's
// frosted tint (themePalette.bg at 0.62) over the blur when set; the default
// is no tint, so a component that already tints itself is not tinted twice.
// Children declared inside the provider render above the blur.

import QtQuick
import QtQuick.Effects

Item {
    id: provider

    property Item source: null
    property bool blurred: true
    property real radius: 0
    // Title-strip downscale (_STRIP_BLUR_FACTOR in window_chrome.py).
    property int blurFactor: 8
    property color tint: themePalette.bg
    property real tintOpacity: 0

    default property alias content: inner.data

    readonly property bool active: provider.blurred && provider.source !== null
                                    && provider.width > 0 && provider.height > 0

    ShaderEffectSource {
        id: backdrop
        anchors.fill: parent
        // Hidden: the MultiEffect draws this texture through the rounded
        // mask. Showing it too painted a square blurred rectangle under the
        // rounded corners of every glass panel (the dock).
        visible: false
        live: true
        recursive: true
        sourceItem: provider.source
        // Render the grab at 1/blurFactor, like blurred_backdrop() does for
        // the title strip; the upscale under the mask is the blur.
        textureSize: Qt.size(Math.max(1, Math.round(provider.width / provider.blurFactor)),
                             Math.max(1, Math.round(provider.height / provider.blurFactor)))
        sourceRect: {
            if (provider.source === null) {
                return Qt.rect(0, 0, provider.width, provider.height)
            }
            const point = provider.mapToItem(provider.source, 0, 0)
            return Qt.rect(point.x, point.y, provider.width, provider.height)
        }
    }

    Rectangle {
        id: radiusMask
        anchors.fill: parent
        radius: provider.radius
        visible: false
        layer.enabled: true
    }

    MultiEffect {
        anchors.fill: parent
        visible: provider.active
        source: backdrop
        maskEnabled: true
        maskSource: radiusMask
    }

    Rectangle {
        anchors.fill: parent
        radius: provider.radius
        visible: provider.tintOpacity > 0
        color: provider.tint
        opacity: provider.tintOpacity
    }

    Item {
        id: inner
        anchors.fill: parent
    }
}
