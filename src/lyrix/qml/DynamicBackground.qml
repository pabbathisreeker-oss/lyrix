import QtQuick

Item {
    id: root
    required property var bridge

    readonly property color c0: bridge.gradientColors.length > 0 ? bridge.gradientColors[0] : "#0E111A"
    readonly property color c1: bridge.gradientColors.length > 1 ? bridge.gradientColors[1] : "#1E1A3A"
    readonly property color c2: bridge.gradientColors.length > 2 ? bridge.gradientColors[2] : "#4A3AA8"
    readonly property color c3: bridge.gradientColors.length > 3 ? bridge.gradientColors[3] : "#2A2454"

    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop {
                position: 0.0
                color: root.c0
                Behavior on color { ColorAnimation { duration: 900 } }
            }
            GradientStop {
                position: 0.55
                color: root.c1
                Behavior on color { ColorAnimation { duration: 900 } }
            }
            GradientStop {
                position: 1.0
                color: "#090B11"
            }
        }
    }

    // Ambient glow orb 1
    Rectangle {
        id: orb1
        width: Math.max(parent.width, parent.height) * 0.62
        height: width
        radius: width / 2
        color: root.c2
        opacity: 0.24 * root.bridge.glowIntensity
        x: parent.width * 0.12
        y: -height * 0.28

        Behavior on color { ColorAnimation { duration: 1000 } }

        SequentialAnimation on x {
            running: root.visible && root.bridge.animationsEnabled
            loops: Animation.Infinite
            NumberAnimation {
                to: root.width * 0.36
                duration: Math.max(6000, 14000 / Math.max(0.2, root.bridge.animationIntensity))
                easing.type: Easing.InOutSine
            }
            NumberAnimation {
                to: root.width * 0.12
                duration: Math.max(6000, 14000 / Math.max(0.2, root.bridge.animationIntensity))
                easing.type: Easing.InOutSine
            }
        }
    }

    // Ambient glow orb 2
    Rectangle {
        id: orb2
        width: Math.max(parent.width, parent.height) * 0.55
        height: width
        radius: width / 2
        color: root.c3
        opacity: 0.22 * root.bridge.glowIntensity
        x: parent.width * 0.52
        y: parent.height * 0.42

        Behavior on color { ColorAnimation { duration: 1000 } }

        SequentialAnimation on y {
            running: root.visible && root.bridge.animationsEnabled
            loops: Animation.Infinite
            NumberAnimation {
                to: root.height * 0.24
                duration: Math.max(7000, 16000 / Math.max(0.2, root.bridge.animationIntensity))
                easing.type: Easing.InOutSine
            }
            NumberAnimation {
                to: root.height * 0.42
                duration: Math.max(7000, 16000 / Math.max(0.2, root.bridge.animationIntensity))
                easing.type: Easing.InOutSine
            }
        }
    }

    // Subtle dark scrim for text contrast
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0.03, 0.04, 0.07, root.bridge.darkOverlayOpacity * 0.5)
    }
}
