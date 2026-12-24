import QtQuick

// Echo Trail formation: current word stays centered and luminous while earlier words trail behind.
Item {
    id: root
    property var bridge: parent ? parent.bridge : null

    Repeater {
        model: root.bridge.currentWords
        delegate: Item {
            id: node
            required property int index
            required property var modelData

            readonly property int activeIdx: root.bridge.activeWordIndex
            readonly property int distanceBehind: activeIdx - index
            readonly property bool isVisibleWord: activeIdx >= index && distanceBehind <= 4

            // Current active word centers cleanly; earlier words drift upward/left as a fading echo trail
            readonly property real targetX: root.width * 0.50 - (distanceBehind * root.width * 0.11 * root.bridge.formationIntensity)
            readonly property real targetY: root.height * 0.52 - (distanceBehind * root.height * 0.09)

            x: targetX - width / 2
            y: targetY - height / 2
            width: lbl.implicitWidth
            height: lbl.implicitHeight
            visible: isVisibleWord
            opacity: modelData.isActive ? 1.0 : Math.max(0.14, 0.72 - distanceBehind * 0.18)
            scale: modelData.isActive ? 1.08 : Math.max(0.55, 0.86 - distanceBehind * 0.08)

            Behavior on x { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
            Behavior on y { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 320; easing.type: Easing.OutCubic } }
            Behavior on opacity { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 280 } }
            Behavior on scale { enabled: root.bridge.animationsEnabled; NumberAnimation { duration: 300; easing.type: Easing.OutCubic } }

            // Subtle trailing echo duplicate on active word only (zero clutter)
            Text {
                x: -8
                y: -4
                visible: node.modelData.isActive
                text: node.modelData.text.trim()
                color: root.bridge.accentColor
                opacity: 0.28
                font.family: "Segoe UI Variable"
                font.pixelSize: Math.max(38, Math.min(64, root.Window.height * 0.058))
                font.weight: Font.Bold
            }

            Text {
                x: 0; y: 2
                text: node.modelData.text.trim()
                color: Qt.rgba(0, 0, 0, 0.55)
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(38, Math.min(64, root.Window.height * 0.058)) : Math.max(20, Math.min(30, root.Window.height * 0.028))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
            Text {
                id: lbl
                text: node.modelData.text.trim()
                color: node.modelData.isActive ? "#FFFFFF" : root.bridge.clockTintColor
                font.family: "Segoe UI Variable"
                font.pixelSize: node.modelData.isActive ? Math.max(38, Math.min(64, root.Window.height * 0.058)) : Math.max(20, Math.min(30, root.Window.height * 0.028))
                font.weight: node.modelData.isActive ? Font.Bold : Font.Medium
            }
        }
    }
}
