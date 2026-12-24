import QtQuick

// Bloom formation: words open outward radially from a central anchor like flower petals.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    function wordPos(index, totalCount) {
        var cx = root.width * 0.50
        var cy = root.height * 0.50
        if (totalCount <= 1) {
            return { x: cx, y: cy }
        }
        var angle = (index / totalCount) * Math.PI * 2 - Math.PI / 2
        var ringScale = (index % 2 === 0) ? 1.0 : 0.72
        var rx = root.width * 0.34 * ringScale * Math.min(1.15, 0.75 + 0.25 * root.bridge.formationIntensity)
        var ry = root.height * 0.32 * ringScale * Math.min(1.15, 0.75 + 0.25 * root.bridge.formationIntensity)
        return {
            x: cx + Math.cos(angle) * rx,
            y: cy + Math.sin(angle) * ry
        }
    }

    Connections {
        target: root.bridge
        function onLyricsChanged() { bloomCanvas.requestPaint() }
        function onSettingsChanged() { bloomCanvas.requestPaint() }
    }
    onWidthChanged: bloomCanvas.requestPaint()
    onHeightChanged: bloomCanvas.requestPaint()
    Component.onCompleted: bloomCanvas.requestPaint()

    Canvas {
        id: bloomCanvas
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            var cx = width * 0.50
            var cy = height * 0.50
            var words = root.bridge.currentWords
            var activeIdx = root.bridge.activeWordIndex
            if (!words || words.length === 0 || activeIdx < 0) return

            var limit = Math.min(words.length - 1, activeIdx)
            for (var i = 0; i <= limit; i++) {
                var pt = root.wordPos(i, words.length)
                ctx.strokeStyle = (i === activeIdx) ? "rgba(255,255,255,0.48)" : "rgba(255,255,255,0.20)"
                ctx.lineWidth = (i === activeIdx) ? 1.6 : 1.0
                ctx.beginPath()
                ctx.moveTo(cx, cy)
                ctx.lineTo(pt.x, pt.y)
                ctx.stroke()
            }
        }
    }

    // Central bloom core
    Rectangle {
        width: 12
        height: 12
        radius: 6
        anchors.centerIn: parent
        color: root.bridge.accentColor
        opacity: 0.85
    }

    Repeater {
        model: root.bridge.currentWords
        delegate: Item {
            id: node
            required property int index
            required property var modelData
            readonly property var pt: root.wordPos(index, root.bridge.currentWords.length)
            readonly property bool isRevealed: root.bridge.activeWordIndex >= index

            x: (isRevealed ? pt.x : root.width * 0.50) - width / 2
            y: (isRevealed ? pt.y : root.height * 0.50) - height / 2
            width: lbl.implicitWidth
            height: lbl.implicitHeight
            visible: isRevealed
            opacity: modelData.isActive ? 1.0 : (modelData.isPast ? 0.70 : 0.0)
            scale: modelData.isActive ? 1.06 : 0.82

            Behavior on x { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 340; easing.type: Easing.OutBack } }
            Behavior on y { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 340; easing.type: Easing.OutBack } }
            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 240 } }

            Text {
                x: 0; y: 2
                text: node.modelData.text.trim()
                color: Qt.rgba(0, 0, 0, 0.55)
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(58, root.Window.height * 0.054)) : Math.max(16, Math.min(22, root.Window.height * 0.021))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
            Text {
                id: lbl
                text: node.modelData.text.trim()
                color: node.modelData.isActive ? "#FFFFFF" : root.bridge.clockTintColor
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(58, root.Window.height * 0.054)) : Math.max(16, Math.min(22, root.Window.height * 0.021))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
        }
    }
}
