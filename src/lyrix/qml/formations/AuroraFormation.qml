import QtQuick

// Aurora formation: words float along curved northern-lights luminous ribbons.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    property real shimmerOpacity: 0.30

    SequentialAnimation on shimmerOpacity {
        running: root.visible && root.bridge.animationsEnabled && root.bridge.isPlaying
        loops: Animation.Infinite
        NumberAnimation { to: 0.48; duration: 3200; easing.type: Easing.InOutSine }
        NumberAnimation { to: 0.24; duration: 3200; easing.type: Easing.InOutSine }
    }

    function wordPos(index, totalCount) {
        if (totalCount <= 1) {
            return { x: root.width * 0.50, y: root.height * 0.50 }
        }
        var u = index / Math.max(1, totalCount - 1)
        var x = root.width * (0.12 + u * 0.76)
        // Smooth gentle arch across the ribbon
        var arch = Math.sin(u * Math.PI) * (root.height * 0.22 * root.bridge.formationIntensity)
        var y = root.height * 0.62 - arch
        return { x: x, y: y }
    }

    // Lightweight curved gradient ribbon backdrop (zero MultiEffect overhead)
    Rectangle {
        width: parent.width * 0.92
        height: Math.max(90, parent.height * 0.32)
        radius: height / 2
        anchors.centerIn: parent
        rotation: -6
        opacity: root.shimmerOpacity * root.bridge.formationIntensity
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "transparent" }
            GradientStop { position: 0.25; color: root.bridge.dominantColors.length > 0 ? root.bridge.dominantColors[0] : "#5BB8D4" }
            GradientStop { position: 0.55; color: root.bridge.accentColor }
            GradientStop { position: 0.80; color: root.bridge.dominantColors.length > 1 ? root.bridge.dominantColors[1] : "#7C6AF6" }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    Repeater {
        model: root.bridge.currentWords
        delegate: Item {
            id: node
            required property int index
            required property var modelData
            readonly property var pt: root.wordPos(index, root.bridge.currentWords.length)
            readonly property bool isRevealed: root.bridge.activeWordIndex >= index

            x: pt.x - width / 2
            y: pt.y - height / 2
            width: lbl.implicitWidth
            height: lbl.implicitHeight
            visible: isRevealed
            opacity: modelData.isActive ? 1.0 : (modelData.isPast ? 0.74 : 0.0)
            scale: modelData.isActive ? 1.04 : 0.84

            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 260 } }
            Behavior on scale { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }

            Text {
                x: 0; y: 2
                text: node.modelData.text.trim()
                color: Qt.rgba(0, 0, 0, 0.55)
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(58, root.Window.height * 0.054)) : Math.max(16, Math.min(23, root.Window.height * 0.022))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
            Text {
                id: lbl
                text: node.modelData.text.trim()
                color: node.modelData.isActive ? "#FFFFFF" : root.bridge.clockTintColor
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(58, root.Window.height * 0.054)) : Math.max(16, Math.min(23, root.Window.height * 0.022))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
        }
    }
}
