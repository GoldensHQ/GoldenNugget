// Shared segmented filter / selector: the QML port of the legacy QtWidgets
// IOSSegmentedFilter (awesomeui/controls.py) with the "segmented_filter"
// stylesheet from src/gui/theme/styles.py - gradient track, sheen on the
// checked segment and 13px labels. Every page uses this instead of drawing
// its own chips, so Tweaks, Daemons and PosterBoard share one look.
//
// ``model`` is an array of strings or objects. Objects are read through
// ``labelRole`` / ``valueRole`` (default "label" / "value"); a plain string
// uses its index as the value. ``currentValue`` is the selected segment's
// value (normally a controller property); clicking one emits
// ``activated(index, value)`` for the page to update that controller.

import QtQuick
import QtQuick.Controls

Item {
    id: root

    property var model: []
    property string labelRole: "label"
    property string valueRole: "value"
    property var currentValue: undefined
    property int fontSize: 13

    signal activated(int index, var value)

    readonly property int count: model ? model.length : 0
    // Every segment is as wide as the widest label plus the 12px side
    // paddings, exactly like the legacy QHBoxLayout distributed the buttons.
    readonly property real segmentWidth: {
        var widest = 0
        for (var i = 0; i < measure.children.length; ++i) {
            var child = measure.children[i]
            widest = Math.max(widest, child.implicitWidth)
        }
        return widest + 24
    }

    implicitWidth: count > 0 ? count * segmentWidth + (count - 1) * 3 + 8 : 0
    implicitHeight: 44

    // Hidden metrics row: one Text per label, so segmentWidth follows the
    // current font and translated labels.
    Row {
        id: measure
        visible: false
        Repeater {
            model: root.count
            delegate: Text {
                required property int index
                text: root.labelAt(index)
                font.pixelSize: root.fontSize
                font.weight: Font.DemiBold
            }
        }
    }

    function entryAt(index) {
        if (!model || index < 0 || index >= model.length)
            return null
        var entry = model[index]
        if (entry === null || entry === undefined)
            return null
        return typeof entry === "object"
                ? entry
                : { label: String(entry), value: index }
    }

    function labelAt(index) {
        var entry = entryAt(index)
        if (!entry)
            return ""
        var label = entry[root.labelRole]
        if (label === undefined)
            label = entry.label
        return label === undefined ? "" : String(label)
    }

    function valueAt(index) {
        var entry = entryAt(index)
        if (!entry)
            return undefined
        var value = entry[root.valueRole]
        return value === undefined ? entry.value : value
    }

    Rectangle {
        id: track
        anchors.fill: parent
        radius: themePalette.original ? 12 : themePalette.metrics.card
        border.width: 1
        border.color: Qt.rgba(1, 1, 1, 40 / 255)
        gradient: Gradient {
            GradientStop { position: 0.0; color: themePalette.chip }
            GradientStop { position: 0.12; color: themePalette.card }
            GradientStop { position: 1.0; color: themePalette.card }
        }

        Row {
            id: segments
            anchors.fill: parent
            anchors.margins: 4
            spacing: 3

            Repeater {
                model: root.count

                delegate: Button {
                    id: segment
                    required property int index

                    readonly property bool selected:
                        root.valueAt(index) === root.currentValue

                    width: root.count > 0
                           ? (segments.width - (root.count - 1) * segments.spacing)
                             / root.count
                           : 0
                    height: segments.height
                    leftPadding: 12
                    rightPadding: 12
                    topPadding: 0
                    bottomPadding: 0
                    text: root.labelAt(index)
                    onClicked: root.activated(index, root.valueAt(index))

                    Accessible.role: Accessible.Button
                    Accessible.name: root.labelAt(index)

                    HoverHandler {
                        id: hover
                        cursorShape: Qt.PointingHandCursor
                    }

                    background: Rectangle {
                        radius: themePalette.metrics.small
                        color: "transparent"

                        SelectionMark { selected: segment.selected }

                        // Hover wash: rgba(255, 255, 255, 20).
                        Rectangle {
                            anchors.fill: parent
                            radius: parent.radius
                            visible: hover.hovered && !segment.selected
                            color: Qt.rgba(1, 1, 1, 20 / 255)
                        }

                        // Checked segment: white sheen over bg_tertiary with the
                        // brighter rim of the stylesheet's :checked rule.
                        Rectangle {
                            anchors.fill: parent
                            radius: parent.radius
                            visible: segment.selected && themePalette.original
                            border.width: 1
                            border.color: Qt.rgba(1, 1, 1, 90 / 255)
                            gradient: Gradient {
                                GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 45 / 255) }
                                GradientStop { position: 1.0; color: themePalette.chip }
                            }
                        }
                    }

                    contentItem: Text {
                        text: segment.text
                        color: segment.selected || hover.hovered
                               ? themePalette.text : themePalette.muted
                        font.pixelSize: root.fontSize
                        font.weight: segment.selected ? Font.DemiBold : Font.Medium
                        horizontalAlignment: Text.AlignHCenter
                        verticalAlignment: Text.AlignVCenter
                        elide: Text.ElideRight
                    }
                }
            }
        }
    }
}
