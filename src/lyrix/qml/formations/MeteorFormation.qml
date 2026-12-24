import QtQuick

// Meteor formation: words travel along diagonal paths with tapered meteor light streaks.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    function wordPos(index, totalCount) {
        if (totalCount <= 1) {
            return { x: root.width * 0.50, y: root.height * 0.50 }
        }
        var u = index / Math.max(1, totalCount - 1)
        var flip = (root.bridge.activeLineIndex % 2 === 1)
        var x = root.width * (flip ? (0.86 - u * 0.72) : (0.14 + u * 0.72))
        var y = root.height * (0.20 + u * 0.62)
        return { x: x, y: y }
    }

    Connections {
        target: root.bridge
        function onLyricsChanged() { meteorCanvas.requestPaint() }
        function onSettingsChanged() { meteorCanvas.requestPaint() }
    }
    onWidthChanged: meteorCanvas.requestPaint()
    onHeightChanged: meteorCanvas.requestPaint()
    Component.onCompleted: meteorCanvas.requestPaint()

    Canvas {
        id: meteorCanvas
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            var words = root.bridge.currentWords
            var activeIdx = root.bridge.activeWordIndex
            if (!words || words.length === 0 || activeIdx < 0) return

            var limit = Math.min(words.length - 1, activeIdx)
            var flip = (root.bridge.activeLineIndex % 2 === 1)
            var dx = flip ? 64 : -64
            var dy = -42

            for (var i = 0; i <= limit; i++) {
                var pt = root.wordPos(i, words.length)
                var grad = ctx.createLinearGradient(pt.x + dx, pt.y + dy, pt.x, pt.y)
                grad.addColorStop(0.0, "rgba(255, 255, 255, 0.0)")
                grad.addColorStop(1.0, (i === activeIdx) ? "rgba(255, 255, 255, 0.85)" : "rgba(255, 255, 255, 0.30)")
                ctx.strokeStyle = grad
                ctx.lineWidth = (i === activeIdx) ? 2.4 : 1.2
                ctx.beginPath()
                ctx.moveTo(pt.x + dx, pt.y + dy)
                ctx.lineTo(pt.x, pt.y)
                ctx.stroke()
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
            scale: modelData.isActive ? 1.05 : 0.82

            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 220 } }
            Behavior on scale { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 240; easing.type: Easing.OutCubic } }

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
