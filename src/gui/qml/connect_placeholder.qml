// Full-screen "no device connected" Liquid Glass placeholder.
// connectController comes from src/gui/ios/connect_placeholder.py.

import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

Rectangle {
    id: root
    color: themePalette.bg

    readonly property color toneColor: connectController.tone === "error"
                                       ? themePalette.error
                                       : connectController.tone === "warning"
                                         ? themePalette.warning
                                         : themePalette.accent
    readonly property bool motionEnabled: connectController.animating
                                          && !connectController.reduceMotion

    // Subtle ambient radial glow behind the hero card.
    Canvas {
        id: backdrop
        anchors.fill: parent
        renderStrategy: Canvas.Immediate

        property color tone: root.toneColor
        onToneChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()

        onPaint: {
            const ctx = getContext("2d")
            const w = width
            const h = height
            ctx.clearRect(0, 0, w, h)
            if (w <= 0 || h <= 0)
                return

            const cx = w * 0.5
            const cy = h * 0.44
            const r = Math.max(w, h) * 0.56
            const grad = ctx.createRadialGradient(cx, cy, 0, cx, cy, r)
            grad.addColorStop(0.0, Qt.rgba(tone.r, tone.g, tone.b, 0.12))
            grad.addColorStop(0.45, Qt.rgba(tone.r, tone.g, tone.b, 0.04))
            grad.addColorStop(1.0, Qt.rgba(tone.r, tone.g, tone.b, 0.0))
            ctx.fillStyle = grad
            ctx.fillRect(0, 0, w, h)

            const sx = w * 0.72
            const sy = h * 0.78
            const sr = Math.max(w, h) * 0.36
            const secondary = ctx.createRadialGradient(sx, sy, 0, sx, sy, sr)
            secondary.addColorStop(0.0, Qt.rgba(0.35, 0.55, 0.95, 0.05))
            secondary.addColorStop(1.0, Qt.rgba(0.35, 0.55, 0.95, 0.0))
            ctx.fillStyle = secondary
            ctx.fillRect(0, 0, w, h)
        }
    }

    Flickable {
        id: flick
        anchors.fill: parent
        contentWidth: width
        contentHeight: Math.max(height, wrapper.implicitHeight)
        clip: true
        boundsBehavior: Flickable.StopAtBounds

        ScrollBar.vertical: AppScrollBar {
            anchors.right: parent.right
            anchors.rightMargin: 4
        }

        SmoothWheel {
            flickable: flick
        }

        Item {
            id: wrapper
            width: flick.width
            height: Math.max(flick.height, mainCol.implicitHeight + 36)
            implicitHeight: mainCol.implicitHeight + 36

            ColumnLayout {
                id: mainCol
                anchors.horizontalCenter: parent.horizontalCenter
                anchors.verticalCenter: parent.verticalCenter
                anchors.verticalCenterOffset: 6
                width: Math.min(parent.width - 48, 560)
                spacing: 10

                GlassCard {
                    id: heroCard
                    Layout.fillWidth: true
                    implicitHeight: cardContent.implicitHeight + 40
                    glassRadius: 26
                    insetEdge: true
                    interactive: false
                    reduceMotion: connectController.reduceMotion

                    ColumnLayout {
                        id: cardContent
                        anchors.left: parent.left
                        anchors.right: parent.right
                        anchors.top: parent.top
                        anchors.leftMargin: 28
                        anchors.rightMargin: 28
                        anchors.topMargin: 20
                        spacing: 12

                        // Live status pill
                        Rectangle {
                            id: statusPill
                            Layout.alignment: Qt.AlignHCenter
                            implicitWidth: pillRow.implicitWidth + 24
                            implicitHeight: 28
                            radius: 14
                            color: Qt.rgba(root.toneColor.r, root.toneColor.g, root.toneColor.b, 0.14)
                            border.width: 1
                            border.color: Qt.rgba(root.toneColor.r, root.toneColor.g, root.toneColor.b, 0.36)

                            RowLayout {
                                id: pillRow
                                anchors.centerIn: parent
                                spacing: 8

                                Rectangle {
                                    id: statusDot
                                    Layout.preferredWidth: 8
                                    Layout.preferredHeight: 8
                                    radius: 4
                                    color: root.toneColor
                                    opacity: 1.0

                                    SequentialAnimation on opacity {
                                        running: root.motionEnabled
                                        loops: Animation.Infinite
                                        NumberAnimation { to: 0.35; duration: 750; easing.type: Easing.InOutSine }
                                        NumberAnimation { to: 1.0; duration: 750; easing.type: Easing.InOutSine }
                                    }

                                    onVisibleChanged: if (!visible) opacity = 1.0
                                }

                                Text {
                                    text: connectController.statusBadge
                                    color: root.toneColor
                                    font.pixelSize: 12
                                    font.weight: Font.DemiBold
                                    width: Math.min(implicitWidth, 280)
                                    elide: Text.ElideRight
                                }
                            }
                        }

                        // Hero medallion with radar rings
                        Item {
                            id: medallion
                            Layout.alignment: Qt.AlignHCenter
                            Layout.preferredWidth: 92
                            Layout.preferredHeight: 92

                            // Static subtle halo when idle or reduced motion
                            Rectangle {
                                visible: !root.motionEnabled
                                anchors.centerIn: parent
                                width: 84
                                height: 84
                                radius: 42
                                color: "transparent"
                                border.width: 1
                                border.color: Qt.rgba(root.toneColor.r, root.toneColor.g, root.toneColor.b, 0.22)
                            }

                            // Staggered radar pulse ring 1
                            Rectangle {
                                id: ring1
                                visible: root.motionEnabled
                                anchors.centerIn: parent
                                width: 66
                                height: 66
                                radius: width / 2
                                color: "transparent"
                                border.width: 1.5
                                border.color: root.toneColor
                                opacity: 0.0

                                ParallelAnimation {
                                    running: root.motionEnabled
                                    loops: Animation.Infinite
                                    NumberAnimation {
                                        target: ring1; property: "width"
                                        from: 64; to: 92; duration: 1900; easing.type: Easing.OutCubic
                                    }
                                    NumberAnimation {
                                        target: ring1; property: "height"
                                        from: 64; to: 92; duration: 1900; easing.type: Easing.OutCubic
                                    }
                                    SequentialAnimation {
                                        NumberAnimation {
                                            target: ring1; property: "opacity"
                                            from: 0.55; to: 0.0; duration: 1900; easing.type: Easing.OutCubic
                                        }
                                    }
                                }
                            }

                            // Staggered radar pulse ring 2
                            Rectangle {
                                id: ring2
                                visible: root.motionEnabled
                                anchors.centerIn: parent
                                width: 66
                                height: 66
                                radius: width / 2
                                color: "transparent"
                                border.width: 1.5
                                border.color: root.toneColor
                                opacity: 0.0

                                SequentialAnimation {
                                    running: root.motionEnabled
                                    loops: Animation.Infinite
                                    PauseAnimation { duration: 950 }
                                    ParallelAnimation {
                                        NumberAnimation {
                                            target: ring2; property: "width"
                                            from: 64; to: 92; duration: 1900; easing.type: Easing.OutCubic
                                        }
                                        NumberAnimation {
                                            target: ring2; property: "height"
                                            from: 64; to: 92; duration: 1900; easing.type: Easing.OutCubic
                                        }
                                        NumberAnimation {
                                            target: ring2; property: "opacity"
                                            from: 0.45; to: 0.0; duration: 1900; easing.type: Easing.OutCubic
                                        }
                                    }
                                }
                            }

                            // Inner glass disc
                            Rectangle {
                                id: innerDisc
                                anchors.centerIn: parent
                                width: 66
                                height: 66
                                radius: 33
                                color: themePalette.chip
                                border.width: 1.5
                                border.color: Qt.rgba(root.toneColor.r, root.toneColor.g, root.toneColor.b, 0.45)

                                Image {
                                    anchors.centerIn: parent
                                    width: 34
                                    height: 34
                                    source: qmlIcons.url(connectController.heroIcon, root.toneColor, 34)
                                    sourceSize.width: 34
                                    sourceSize.height: 34
                                    fillMode: Image.PreserveAspectFit
                                    smooth: true
                                }
                            }

                            // Bottom-right mini status badge
                            Rectangle {
                                id: miniBadge
                                visible: connectController.badgeIcon.length > 0
                                width: 24
                                height: 24
                                radius: 12
                                anchors.right: innerDisc.right
                                anchors.bottom: innerDisc.bottom
                                anchors.rightMargin: -4
                                anchors.bottomMargin: -2
                                color: themePalette.elevated
                                border.width: 1
                                border.color: themePalette.border

                                Image {
                                    id: miniIcon
                                    anchors.centerIn: parent
                                    width: 13
                                    height: 13
                                    source: connectController.badgeIcon.length > 0
                                            ? qmlIcons.url(connectController.badgeIcon, root.toneColor, 13)
                                            : ""
                                    sourceSize.width: 13
                                    sourceSize.height: 13
                                    fillMode: Image.PreserveAspectFit
                                    smooth: true

                                    RotationAnimation on rotation {
                                        from: 0
                                        to: 360
                                        duration: 1400
                                        loops: Animation.Infinite
                                        running: connectController.busy
                                                 && !connectController.reduceMotion
                                                 && miniBadge.visible
                                    }

                                    Connections {
                                        target: connectController
                                        function onChanged() {
                                            if (!connectController.busy)
                                                miniIcon.rotation = 0
                                        }
                                    }
                                }
                            }
                        }

                        // Title & subtitle
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 6

                            Text {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                text: connectController.title
                                color: themePalette.text
                                font.pixelSize: 22
                                font.weight: Font.DemiBold
                                wrapMode: Text.WordWrap
                            }

                            Text {
                                Layout.fillWidth: true
                                horizontalAlignment: Text.AlignHCenter
                                text: connectController.message
                                color: themePalette.muted
                                font.pixelSize: 14
                                lineHeight: 1.35
                                wrapMode: Text.WordWrap
                            }
                        }

                        // Optional diagnostic / error callout
                        Rectangle {
                            id: detailCallout
                            visible: connectController.detailText.length > 0
                            Layout.fillWidth: true
                            implicitHeight: detailRow.implicitHeight + 16
                            radius: 12
                            readonly property color calloutColor: connectController.detailIsError
                                                                  ? themePalette.error
                                                                  : root.toneColor
                            color: Qt.rgba(calloutColor.r, calloutColor.g, calloutColor.b, 0.10)
                            border.width: 1
                            border.color: Qt.rgba(calloutColor.r, calloutColor.g, calloutColor.b, 0.35)

                            RowLayout {
                                id: detailRow
                                anchors.fill: parent
                                anchors.leftMargin: 14
                                anchors.rightMargin: 14
                                anchors.topMargin: 8
                                anchors.bottomMargin: 8
                                spacing: 10

                                Image {
                                    Layout.alignment: Qt.AlignTop
                                    Layout.topMargin: 1
                                    Layout.preferredWidth: 16
                                    Layout.preferredHeight: 16
                                    source: qmlIcons.url(":/icon/restore-warning.svg",
                                                         detailCallout.calloutColor, 16)
                                    sourceSize.width: 16
                                    sourceSize.height: 16
                                    fillMode: Image.PreserveAspectFit
                                    smooth: true
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: connectController.detailText
                                    color: themePalette.text
                                    font.pixelSize: 12
                                    wrapMode: Text.WordWrap
                                }
                            }
                        }

                        // 3-step horizontal checklist
                        RowLayout {
                            Layout.fillWidth: true
                            spacing: 10

                            Repeater {
                                model: connectController.steps
                                delegate: Rectangle {
                                    id: stepTile
                                    required property var modelData
                                    readonly property string stepStatus: modelData.status
                                    readonly property color stepAccent:
                                        stepStatus === "complete" ? themePalette.success
                                        : stepStatus === "warning" ? themePalette.warning
                                        : stepStatus === "error" ? themePalette.error
                                        : stepStatus === "active" ? themePalette.accent
                                        : themePalette.muted
                                    readonly property string stepIcon:
                                        stepStatus === "complete"
                                        ? ":/icon/check-circle.svg"
                                        : modelData.icon

                                    Layout.fillWidth: true
                                    Layout.preferredWidth: 0
                                    Layout.fillHeight: true
                                    implicitHeight: stepCol.implicitHeight + 16
                                    radius: 14
                                    color: (stepStatus === "active"
                                            || stepStatus === "warning"
                                            || stepStatus === "error")
                                           ? themePalette.chip
                                           : themePalette.elevated
                                    border.width: 1
                                    border.color:
                                        stepStatus === "active" ? themePalette.accent
                                        : stepStatus === "warning" ? themePalette.warning
                                        : stepStatus === "error" ? themePalette.error
                                        : stepStatus === "complete"
                                          ? Qt.rgba(themePalette.success.r,
                                                    themePalette.success.g,
                                                    themePalette.success.b, 0.55)
                                          : Qt.rgba(themePalette.border.r,
                                                    themePalette.border.g,
                                                    themePalette.border.b, 0.65)
                                    opacity: stepStatus === "pending" ? 0.68 : 1.0

                                    ColumnLayout {
                                        id: stepCol
                                        anchors.centerIn: parent
                                        width: parent.width - 14
                                        spacing: 4

                                        Image {
                                            Layout.alignment: Qt.AlignHCenter
                                            Layout.preferredWidth: 22
                                            Layout.preferredHeight: 22
                                            source: qmlIcons.url(stepTile.stepIcon,
                                                                 stepTile.stepAccent, 22)
                                            sourceSize.width: 22
                                            sourceSize.height: 22
                                            fillMode: Image.PreserveAspectFit
                                            smooth: true
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            horizontalAlignment: Text.AlignHCenter
                                            text: stepTile.modelData.title
                                            color: stepTile.stepStatus === "pending"
                                                   ? themePalette.muted : themePalette.text
                                            font.pixelSize: 12
                                            font.weight: Font.DemiBold
                                            wrapMode: Text.WordWrap
                                        }

                                        Text {
                                            Layout.fillWidth: true
                                            horizontalAlignment: Text.AlignHCenter
                                            text: stepTile.modelData.caption
                                            color: themePalette.muted
                                            font.pixelSize: 11
                                            wrapMode: Text.WordWrap
                                        }
                                    }
                                }
                            }
                        }

                        // Indeterminate activity bar (fixed slot, no layout jump)
                        Rectangle {
                            id: activityTrack
                            Layout.fillWidth: true
                            Layout.preferredHeight: 4
                            radius: 2
                            color: themePalette.track
                            clip: true
                            opacity: connectController.animating ? 1.0 : 0.0

                            Behavior on opacity {
                                NumberAnimation {
                                    duration: connectController.reduceMotion ? 0 : 200
                                    easing.type: Easing.OutCubic
                                }
                            }

                            Rectangle {
                                id: activityPill
                                anchors.top: parent.top
                                anchors.bottom: parent.bottom
                                width: parent.width * 0.34
                                radius: 2
                                color: root.toneColor
                                x: connectController.reduceMotion
                                   ? (parent.width - width) * 0.5
                                   : 0

                                SequentialAnimation on x {
                                    running: root.motionEnabled
                                    loops: Animation.Infinite
                                    NumberAnimation {
                                        from: 0
                                        to: Math.max(0, activityTrack.width - activityPill.width)
                                        duration: 1200
                                        easing.type: Easing.InOutCubic
                                    }
                                    NumberAnimation {
                                        from: Math.max(0, activityTrack.width - activityPill.width)
                                        to: 0
                                        duration: 1200
                                        easing.type: Easing.InOutCubic
                                    }
                                }
                            }
                        }

                        // Action buttons
                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: 8

                            LiquidAction {
                                id: refreshButton
                                objectName: "refreshButton"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 44
                                label: connectController.refreshLabel
                                iconPath: ":/icon/arrow-clockwise.svg"
                                enabled: !connectController.busy
                                onClicked: connectController.refresh()
                            }

                            LiquidAction {
                                id: browseButton
                                objectName: "browseButton"
                                Layout.fillWidth: true
                                Layout.preferredHeight: 42
                                label: connectController.continueLabel
                                iconPath: ":/icon/compass.svg"
                                secondary: true
                                onClicked: connectController.continueWithoutPhone()
                            }
                        }
                    }
                }

                // Footer hint
                Text {
                    Layout.fillWidth: true
                    horizontalAlignment: Text.AlignHCenter
                    text: connectController.footerHint
                    color: themePalette.muted
                    font.pixelSize: 12
                    opacity: 0.85
                    wrapMode: Text.WordWrap
                }
            }
        }
    }
}
