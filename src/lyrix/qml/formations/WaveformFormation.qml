import QtQuick

// Waveform formation: words ride a smooth musical soundwave curve across the screen.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    function wordPos(index, totalCount) {
        if (totalCount <= 1) {
            return { x: root.width * 0.50, y: root.height * 0.50 }
        }
        var u = index / Math.max(1, totalCount - 1)
        var x = root.width * (0.10 + u * 0.80)
        var amp = root.height * 0.24 * root.bridge.formationIntensity
        var phase = (root.bridge.activeLineIndex % 4) * 0.7
        var y = root.height * 0.50 + Math.sin(u * Math.PI * 2.2 + phase) * amp
        return { x: x, y: y }
    }

    Connections {
        target: root.bridge
        function onLyricsChanged() { waveCanvas.requestPaint() }
        function onSettingsChanged() { waveCanvas.requestPaint() }
    }
    onWidthChanged: waveCanvas.requestPaint()
    onHeightChanged: waveCanvas.requestPaint()
    Component.onCompleted: waveCanvas.requestPaint()

    Canvas {
        id: waveCanvas
        anchors.fill: parent
        onPaint: {
            var ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            var amp = height * 0.24 * root.bridge.formationIntensity
            var phase = (root.bridge.activeLineIndex % 4) * 0.7

            // Primary soundwave curve
            ctx.strokeStyle = "rgba(255, 255, 255, 0.32)"
            ctx.lineWidth = 1.6
            ctx.beginPath()
            for (var i = 0; i <= 64; i++) {
                var u = i / 64.0
                var x = width * (0.08 + u * 0.84)
                var y = height * 0.50 + Math.sin(u * Math.PI * 2.2 + phase) * amp
                if (i === 0) ctx.moveTo(x, y)
                else ctx.lineTo(x, y)
            }
            ctx.stroke()

            // Secondary harmonic curve
            ctx.strokeStyle = "rgba(255, 255, 255, 0.12)"
            ctx.lineWidth = 1.0
            ctx.beginPath()
            for (var j = 0; j <= 64; j++) {
                var u2 = j / 64.0
                var x2 = width * (0.08 + u2 * 0.84)
                var y2 = height * 0.50 + Math.sin(u2 * Math.PI * 2.2 + phase + 0.65) * (amp * 0.6)
                if (j === 0) ctx.moveTo(x2, y2)
                else ctx.lineTo(x2, y2)
            }
            ctx.stroke()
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
            scale: modelData.isActive ? 1.06 : 0.82

            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 220 } }
            Behavior on scale { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 250; easing.type: Easing.OutCubic } }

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
