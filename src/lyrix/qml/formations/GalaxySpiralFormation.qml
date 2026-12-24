import QtQuick

// Galaxy Spiral formation: words expand outward along a golden-angle spiral trajectory.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    function wordPos(index, totalCount) {
        var cx = root.width * 0.50
        var cy = root.height * 0.50
        if (totalCount <= 1) {
            return { x: cx, y: cy }
        }
        var t = (index + 1) / Math.max(2, totalCount)
        var angle = index * 1.45 + (root.bridge.activeLineIndex % 5) * 0.6
        var maxRx = root.width * 0.38
        var maxRy = root.height * 0.34
        return {
            x: cx + Math.cos(angle) * maxRx * Math.sqrt(t),
            y: cy + Math.sin(angle) * maxRy * Math.sqrt(t)
        }
    }

    Connections {
        target: root.bridge
        function onLyricsChanged() { spiralCanvas.requestPaint() }
        function onSettingsChanged() { spiralCanvas.requestPaint() }
    }
    onWidthChanged: spiralCanvas.requestPaint()
    onHeightChanged: spiralCanvas.requestPaint()
    Component.onCompleted: spiralCanvas.requestPaint()

    Canvas {
        id: spiralCanvas
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            var cx = width * 0.50
            var cy = height * 0.50

            // Subtle spiral trajectory curve + minimal star dust (12 lightweight dots)
            ctx.strokeStyle = "rgba(255, 255, 255, 0.22)"
            ctx.lineWidth = 1.0
            ctx.beginPath()
            var steps = 48
            for (var s = 0; s <= steps; s++) {
                var u = s / steps
                var a = u * Math.PI * 3.2 + (root.bridge.activeLineIndex % 5) * 0.6
                var px = cx + Math.cos(a) * (width * 0.38) * Math.sqrt(u)
                var py = cy + Math.sin(a) * (height * 0.34) * Math.sqrt(u)
                if (s === 0) ctx.moveTo(px, py)
                else ctx.lineTo(px, py)
            }
            ctx.stroke()

            var words = root.bridge.currentWords
            var activeIdx = root.bridge.activeWordIndex
            if (words && activeIdx >= 0) {
                var limit = Math.min(words.length - 1, activeIdx)
                for (var j = 0; j <= limit; j++) {
                    var pt = root.wordPos(j, words.length)
                    ctx.fillStyle = (j === activeIdx) ? "rgba(255,255,255,0.9)" : "rgba(255,255,255,0.45)"
                    ctx.beginPath()
                    ctx.arc(pt.x, pt.y, (j === activeIdx) ? 5.0 : 2.5, 0, Math.PI * 2)
                    ctx.fill()
                }
            }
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
            opacity: modelData.isActive ? 1.0 : (modelData.isPast ? 0.68 : 0.0)
            scale: modelData.isActive ? 1.0 : 0.80

            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 240 } }
            Behavior on scale { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 280; easing.type: Easing.OutCubic } }

            Text {
                x: 0; y: 2
                text: node.modelData.text.trim()
                color: Qt.rgba(0, 0, 0, 0.55)
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(58, root.Window.height * 0.054)) : Math.max(15, Math.min(22, root.Window.height * 0.021))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
            Text {
                id: lbl
                text: node.modelData.text.trim()
                color: node.modelData.isActive ? "#FFFFFF" : root.bridge.accentColor
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(58, root.Window.height * 0.054)) : Math.max(15, Math.min(22, root.Window.height * 0.021))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
        }
    }
}
