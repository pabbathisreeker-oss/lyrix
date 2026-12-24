import QtQuick

// Star Constellation formation: widely dispersed words connected by star trails and sparkle nodes.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    readonly property var yBands: [0.22, 0.76, 0.30, 0.82, 0.18, 0.70, 0.36, 0.78]

    function wordPos(index, totalCount) {
        if (totalCount <= 1) {
            return { x: root.width * 0.50, y: root.height * 0.48 }
        }
        var lineSeed = Math.abs(root.bridge.activeLineIndex)
        var xNorm = 0.10 + (index / Math.max(1, totalCount - 1)) * 0.80
        var yNorm = yBands[(index + lineSeed) % yBands.length]
        return { x: root.width * xNorm, y: root.height * yNorm }
    }

    Connections {
        target: root.bridge
        function onLyricsChanged() { canvas.requestPaint() }
        function onSettingsChanged() { canvas.requestPaint() }
    }
    onWidthChanged: canvas.requestPaint()
    onHeightChanged: canvas.requestPaint()
    Component.onCompleted: canvas.requestPaint()

    Canvas {
        id: canvas
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            var words = root.bridge.currentWords
            var activeIdx = root.bridge.activeWordIndex
            if (!words || words.length === 0 || activeIdx < 0) return

            var limit = Math.min(words.length - 1, activeIdx)
            ctx.strokeStyle = "rgba(255, 255, 255, 0.34)"
            ctx.lineWidth = 1.1

            for (var i = 0; i < limit; i++) {
                var p1 = root.wordPos(i, words.length)
                var p2 = root.wordPos(i + 1, words.length)
                ctx.beginPath()
                ctx.moveTo(p1.x, p1.y)
                ctx.lineTo(p2.x, p2.y)
                ctx.stroke()
            }

            for (var j = 0; j <= limit; j++) {
                var pt = root.wordPos(j, words.length)
                var r = (j === activeIdx) ? 8.0 : 4.5
                ctx.fillStyle = (j === activeIdx)
                                ? "rgba(255, 255, 255, 0.90)"
                                : "rgba(255, 255, 255, 0.55)"
                ctx.beginPath()
                ctx.moveTo(pt.x, pt.y - r)
                ctx.lineTo(pt.x + r * 0.28, pt.y - r * 0.28)
                ctx.lineTo(pt.x + r, pt.y)
                ctx.lineTo(pt.x + r * 0.28, pt.y + r * 0.28)
                ctx.lineTo(pt.x, pt.y + r)
                ctx.lineTo(pt.x - r * 0.28, pt.y + r * 0.28)
                ctx.lineTo(pt.x - r, pt.y)
                ctx.lineTo(pt.x - r * 0.28, pt.y - r * 0.28)
                ctx.closePath()
                ctx.fill()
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
            opacity: modelData.isActive ? 1.0 : (modelData.isPast ? 0.72 : 0.0)
            scale: modelData.isActive ? 1.0 : 0.82

            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 240; easing.type: Easing.OutQuad } }
            Behavior on scale { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 260; easing.type: Easing.OutCubic } }

            Text {
                x: 0; y: 2
                text: node.modelData.text.trim()
                color: Qt.rgba(0, 0, 0, 0.55)
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(60, root.Window.height * 0.055)) : Math.max(16, Math.min(24, root.Window.height * 0.022))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
            Text {
                id: lbl
                text: node.modelData.text.trim()
                color: node.modelData.isActive ? "#FFFFFF" : root.bridge.clockTintColor
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(34, Math.min(60, root.Window.height * 0.055)) : Math.max(16, Math.min(24, root.Window.height * 0.022))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
        }
    }
}
