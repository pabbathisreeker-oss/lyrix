import QtQuick

// Orbit formation: words revolve along an elliptical orbit around a central luminous star.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    property real orbitAngleOffset: 0.0

    NumberAnimation on orbitAngleOffset {
        running: root.visible && root.bridge.animationsEnabled && root.bridge.isPlaying
        from: 0.0
        to: Math.PI * 2
        duration: Math.max(16000, Math.round(32000 / Math.max(0.3, root.bridge.formationIntensity)))
        loops: Animation.Infinite
    }

    function wordPos(index, totalCount) {
        var cx = root.width * 0.50
        var cy = root.height * 0.50
        if (totalCount <= 1) {
            return { x: cx, y: cy }
        }
        var rx = root.width * 0.36 * Math.min(1.1, 0.75 + 0.25 * root.bridge.formationIntensity)
        var ry = root.height * 0.31 * Math.min(1.1, 0.75 + 0.25 * root.bridge.formationIntensity)
        var angle = root.orbitAngleOffset + (index / totalCount) * Math.PI * 2 - Math.PI / 2
        return {
            x: cx + Math.cos(angle) * rx,
            y: cy + Math.sin(angle) * ry
        }
    }

    Connections {
        target: root.bridge
        function onLyricsChanged() { orbitCanvas.requestPaint() }
        function onSettingsChanged() { orbitCanvas.requestPaint() }
    }
    onWidthChanged: orbitCanvas.requestPaint()
    onHeightChanged: orbitCanvas.requestPaint()
    Component.onCompleted: orbitCanvas.requestPaint()

    // Static crisp orbital ring + central star (zero per-frame canvas redraws)
    Canvas {
        id: orbitCanvas
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            var cx = width * 0.50
            var cy = height * 0.50
            var rx = width * 0.36 * Math.min(1.1, 0.75 + 0.25 * root.bridge.formationIntensity)
            var ry = height * 0.31 * Math.min(1.1, 0.75 + 0.25 * root.bridge.formationIntensity)

            ctx.strokeStyle = "rgba(255, 255, 255, 0.18)"
            ctx.lineWidth = 1.2
            ctx.beginPath()
            ctx.ellipse(cx - rx, cy - ry, rx * 2, ry * 2)
            ctx.stroke()

            ctx.strokeStyle = "rgba(255, 255, 255, 0.08)"
            ctx.beginPath()
            ctx.ellipse(cx - rx * 0.65, cy - ry * 0.65, rx * 1.3, ry * 1.3)
            ctx.stroke()
        }
    }

    // Central luminous star anchor
    Rectangle {
        width: 14
        height: 14
        radius: 7
        anchors.centerIn: parent
        color: root.bridge.accentColor
        opacity: 0.75
        border.color: "#FFFFFF"
        border.width: 2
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
            width: lbl.implicitWidth + 16
            height: lbl.implicitHeight + 8
            visible: isRevealed
            opacity: modelData.isActive ? 1.0 : (modelData.isPast ? 0.68 : 0.0)
            scale: modelData.isActive ? 1.08 : 0.84

            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 240 } }
            Behavior on scale { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }

            Rectangle {
                anchors.fill: parent
                radius: height / 2
                color: node.modelData.isActive ? Qt.rgba(1, 1, 1, 0.16) : "transparent"
                border.color: node.modelData.isActive ? root.bridge.accentColor : "transparent"
                border.width: 1
            }

            Text {
                anchors.centerIn: parent
                x: 0; y: 2
                text: node.modelData.text.trim()
                color: Qt.rgba(0, 0, 0, 0.55)
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(32, Math.min(54, root.Window.height * 0.050)) : Math.max(16, Math.min(22, root.Window.height * 0.021))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
            Text {
                id: lbl
                anchors.centerIn: parent
                text: node.modelData.text.trim()
                color: node.modelData.isActive ? "#FFFFFF" : root.bridge.clockTintColor
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(32, Math.min(54, root.Window.height * 0.050)) : Math.max(16, Math.min(22, root.Window.height * 0.021))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
        }
    }
}
