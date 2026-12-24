import QtQuick

Item {
    id: root
    required property var bridge
    focus: true

    property bool settingsOpen: false

    Keys.onEscapePressed: {
        if (settingsOpen) {
            settingsOpen = false
        } else {
            root.bridge.requestExit()
        }
    }

    // Shared 3-mode background renderer (Full / Blurred / Dynamic)
    BackgroundRenderer {
        anchors.fill: parent
        bridge: root.bridge
    }

    // GPU-accelerated flowing perimeter light driven by album art dominant colors
    AmbientEdgeGlow {
        anchors.fill: parent
        bridge: root.bridge
        z: 5
    }

    // TOP CENTRE: Date above large palette-tinted digital clock
    ClockWidget {
        id: clockWidget
        bridge: root.bridge
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top
        anchors.topMargin: Math.max(36, root.height * 0.055)
        z: 8
    }

    // LEFT CENTER: Vertical floating playback controls pill (matching reel 00:05-00:09)
    PlaybackControls {
        id: leftControls
        bridge: root.bridge
        anchors.left: parent.left
        anchors.leftMargin: Math.max(20, root.width * 0.018)
        anchors.verticalCenter: parent.verticalCenter
        z: 10
    }

    // TOP RIGHT: Unobtrusive background mode switcher, settings & exit (brightens on hover)
    Row {
        id: topBar
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: Math.max(20, root.height * 0.024)
        spacing: 8
        z: 12
        opacity: (topBarHover.hovered || root.settingsOpen) ? 1.0 : 0.80
        Behavior on opacity { NumberAnimation { duration: 220 } }

        HoverHandler {
            id: topBarHover
        }

        ModeSelector {
            bridge: root.bridge
            anchors.verticalCenter: parent.verticalCenter
        }

        Rectangle {
            width: 36
            height: 36
            radius: 18
            color: root.settingsOpen
                   ? Qt.rgba(1, 1, 1, 0.30)
                   : (settingsMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.22) : Qt.rgba(1, 1, 1, 0.12))
            border.color: root.settingsOpen ? Qt.rgba(1, 1, 1, 0.62) : Qt.rgba(1, 1, 1, 0.34)
            border.width: 1
            Behavior on color { ColorAnimation { duration: 150 } }

            Text {
                anchors.centerIn: parent
                text: "⚙"
                color: "#FFFFFF"
                font.pixelSize: 15
            }

            MouseArea {
                id: settingsMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.settingsOpen = !root.settingsOpen
            }
        }

        Rectangle {
            width: 36
            height: 36
            radius: 18
            color: exitMouse.containsMouse
                   ? Qt.rgba(0.95, 0.30, 0.35, 0.55)
                   : Qt.rgba(1, 1, 1, 0.12)
            border.color: exitMouse.containsMouse ? Qt.rgba(1, 0.55, 0.58, 0.72) : Qt.rgba(1, 1, 1, 0.34)
            border.width: 1
            Behavior on color { ColorAnimation { duration: 150 } }

            Text {
                anchors.centerIn: parent
                text: "✕"
                color: "#FFFFFF"
                font.pixelSize: 13
            }

            MouseArea {
                id: exitMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.bridge.requestExit()
            }
        }
    }

    // Quick settings drawer
    ImmersiveSettings {
        bridge: root.bridge
        anchors.top: topBar.bottom
        anchors.right: parent.right
        anchors.topMargin: 10
        anchors.rightMargin: Math.max(20, root.height * 0.024)
        visible: root.settingsOpen
        z: 20
    }

    // MAIN LOWER-MIDDLE LYRIC STAGE: Kinetic constellation (word-synced) or single line
    LyricsDisplay {
        bridge: root.bridge
        anchors.top: clockWidget.bottom
        anchors.bottom: bottomCaption.top
        anchors.left: leftControls.right
        anchors.right: parent.right
        anchors.topMargin: Math.max(12, root.height * 0.02)
        anchors.bottomMargin: Math.max(12, root.height * 0.02)
        anchors.leftMargin: Math.max(24, root.width * 0.02)
        anchors.rightMargin: Math.max(48, root.width * 0.05)
        clip: true
        z: 7
    }

    // BOTTOM CENTRE: Subtle quiet track caption
    TrackInfo {
        id: bottomCaption
        bridge: root.bridge
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: Math.max(18, root.height * 0.024)
        z: 8
    }
}
