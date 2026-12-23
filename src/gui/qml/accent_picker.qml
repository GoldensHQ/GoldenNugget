// Accent color swatch row.
// Context: accentController (swatches: name/color/tooltip/selected), themePalette.

import QtQuick
import QtQuick.Controls

Row {
    id: root
    spacing: 10

    Repeater {
        model: accentController.swatches
        delegate: Rectangle {
            id: swatch
            required property var modelData
            width: 32
            height: 32
            radius: 16
            color: modelData.color
            border.width: 3
            border.color: modelData.selected
                          ? themePalette.text
                          : ((swatchHover.containsMouse || swatch.activeFocus)
                             ? themePalette.muted : "transparent")
            activeFocusOnTab: true

            Keys.onReturnPressed: accentController.choose(modelData.name)
            Keys.onSpacePressed: accentController.choose(modelData.name)

            MouseArea {
                id: swatchHover
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: {
                    swatch.forceActiveFocus()
                    accentController.choose(modelData.name)
                }
            }

            ToolTip.visible: swatchHover.containsMouse
            ToolTip.text: modelData.tooltip
        }
    }
}
