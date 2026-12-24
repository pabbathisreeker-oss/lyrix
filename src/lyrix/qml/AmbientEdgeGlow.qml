import QtQuick

// Lightweight GPU-native luminous white perimeter glow matching the reference reel.
Item {
    id: root
    required property var bridge

    visible: root.bridge.edgeGlowEnabled && root.bridge.edgeGlowOpacity > 0.01
    clip: true

    property real pulseFactor: 1.0
    readonly property int spread: Math.max(16, root.bridge.edgeGlowThickness * 2.2)
    readonly property real baseAlpha: root.bridge.edgeGlowOpacity * root.pulseFactor * (0.45 + 0.55 * root.bridge.edgeGlowIntensity)

    SequentialAnimation on pulseFactor {
        running: root.visible && root.bridge.animationsEnabled
        loops: Animation.Infinite
        NumberAnimation {
            to: Math.max(0.65, 0.86 - 0.08 * root.bridge.edgeGlowSpeed)
            duration: Math.max(1200, Math.round(2400 / Math.max(0.2, root.bridge.edgeGlowSpeed)))
            easing.type: Easing.InOutSine
        }
        NumberAnimation {
            to: 1.0
            duration: Math.max(1200, Math.round(2400 / Math.max(0.2, root.bridge.edgeGlowSpeed)))
            easing.type: Easing.InOutSine
        }
    }

    // Top white glow
    Rectangle {
        anchors.top: parent.top
        anchors.left: parent.left
        anchors.right: parent.right
        height: root.spread
        opacity: root.baseAlpha
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.88) }
            GradientStop { position: 0.30; color: Qt.rgba(1, 1, 1, 0.28) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    // Right white glow
    Rectangle {
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        width: root.spread
        opacity: root.baseAlpha
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.70; color: Qt.rgba(1, 1, 1, 0.28) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.88) }
        }
    }

    // Bottom white glow
    Rectangle {
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        anchors.right: parent.right
        height: root.spread
        opacity: root.baseAlpha
        gradient: Gradient {
            orientation: Gradient.Vertical
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.70; color: Qt.rgba(1, 1, 1, 0.28) }
            GradientStop { position: 1.0; color: Qt.rgba(1, 1, 1, 0.88) }
        }
    }

    // Left white glow
    Rectangle {
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.left: parent.left
        width: root.spread
        opacity: root.baseAlpha
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.88) }
            GradientStop { position: 0.30; color: Qt.rgba(1, 1, 1, 0.28) }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    // Crisp luminous outer white hairline framing the display
    Rectangle {
        anchors.fill: parent
        color: "transparent"
        border.color: Qt.rgba(1, 1, 1, 0.55 * root.baseAlpha)
        border.width: 2
    }
}
