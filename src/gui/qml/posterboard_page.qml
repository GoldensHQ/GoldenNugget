// PosterBoard page: tab bar plus the three tabs.
// Context properties set by src/gui/ios/posterboard.py:
//   themePalette, texts, tendieModel, prefsModel, prefsController,
//   pageController, videoController, iconVersion, the tendie card texts
//   (downloadTitle/downloadSubtitle/importTitle/importSubtitle/convertLabel/
//   checkLabel), emptyHint and the guide* texts shared with control_list.qml.

import QtQuick
import QtQuick.Layouts

Item {
    id: root

    // ----- tab bar -----
    Item {
        id: bar
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: 60

        RowLayout {
            anchors.fill: parent
            anchors.leftMargin: 16
            anchors.rightMargin: 16
            anchors.topMargin: 10
            anchors.bottomMargin: 6
            spacing: 8

            SegmentedFilter {
                Layout.fillWidth: true
                model: [
                    { label: texts.tendies, value: 0 },
                    { label: texts.video, value: 1 },
                    { label: texts.preferences, value: 2 }
                ]
                currentValue: pageController.tabIndex
                onActivated: function (index, value) {
                    pageController.setTab(value)
                }
            }

            // Check Package…
            Rectangle {
                width: checkPackageLabel.implicitWidth + 26
                height: 34
                radius: 10
                color: checkHover.containsMouse
                       ? themePalette.surfaceHover : themePalette.card
                border.width: 1
                border.color: themePalette.border

                Text {
                    id: checkPackageLabel
                    anchors.centerIn: parent
                    width: Math.max(0, parent.width - 16)
                    horizontalAlignment: Text.AlignHCenter
                    elide: Text.ElideRight
                    text: texts.checkPackage
                    color: themePalette.text
                    font.pixelSize: 12
                    font.weight: Font.DemiBold
                }
                MouseArea {
                    id: checkHover
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: pageController.checkPackage()
                }
            }
        }
    }

    // ----- tabs -----
    StackLayout {
        anchors.top: bar.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        anchors.bottom: parent.bottom
        currentIndex: pageController.tabIndex

        Item {
            Loader {
                id: tendiesLoader
                anchors.fill: parent
                source: "posterboard_tendies.qml"
                onLoaded: item.anchors.fill = tendiesLoader
            }
        }

        Item {
            Loader {
                id: videoLoader
                anchors.fill: parent
                source: "posterboard_video.qml"
                onLoaded: item.anchors.fill = videoLoader
            }
        }

        Item {
            Loader {
                id: prefsLoader
                anchors.fill: parent
                source: "posterboard_prefs.qml"
                onLoaded: item.anchors.fill = prefsLoader
            }
        }
    }
}
