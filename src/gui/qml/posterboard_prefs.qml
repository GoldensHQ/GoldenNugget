// PosterBoard Preferences tab: search field, All/Used/Unused filter and the
// shared QML control list. Context properties set by
// src/gui/ios/posterboard.py / posterboard_prefs_qml.py:
//   themePalette, texts, prefsModel, prefsController, controlModel,
//   iconVersion, emptyHint and the guide* texts.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Item {
    id: root

    ColumnLayout {
        anchors.fill: parent
        anchors.leftMargin: 16
        anchors.rightMargin: 16
        anchors.topMargin: 16
        spacing: 10

        RowLayout {
            Layout.fillWidth: true
            spacing: 8

            TextField {
                id: search
                Layout.fillWidth: true
                placeholderText: texts.search
                placeholderTextColor: themePalette.muted
                color: themePalette.text
                font.pixelSize: 13
                background: Rectangle {
                    color: themePalette.input
                    radius: themePalette.original ? 10 : themePalette.metrics.small
                }
                onTextChanged: prefsController.applyFilter(text, filter.currentMode)
            }

            SegmentedFilter {
                id: filter
                property string currentMode: "all"

                model: [
                    { label: texts.all, value: "all" },
                    { label: texts.used, value: "enabled" },
                    { label: texts.unused, value: "disabled" }
                ]
                currentValue: currentMode
                onActivated: function (index, value) {
                    currentMode = value
                    prefsController.applyFilter(search.text, currentMode)
                }
            }
        }

        Loader {
            id: listLoader
            Layout.fillWidth: true
            Layout.fillHeight: true
            source: "control_list.qml"
            onLoaded: item.anchors.fill = listLoader
        }
    }
}
