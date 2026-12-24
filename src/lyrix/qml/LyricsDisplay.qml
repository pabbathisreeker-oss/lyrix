import QtQuick

// Lightweight formation host using QML Loader so only ONE formation exists in memory at a time.
Item {
    id: root
    required property var bridge

    function formationSource(id) {
        switch (id) {
            case "orbit": return "formations/OrbitFormation.qml"
            case "galaxy_spiral": return "formations/GalaxySpiralFormation.qml"
            case "waveform": return "formations/WaveformFormation.qml"
            case "aurora": return "formations/AuroraFormation.qml"
            case "bloom": return "formations/BloomFormation.qml"
            case "echo_trail": return "formations/EchoTrailFormation.qml"
            case "meteor": return "formations/MeteorFormation.qml"
            case "constellation":
            default:
                return "formations/ConstellationFormation.qml"
        }
    }

    // WORD-SYNCED MODE: Dynamically load only the selected formation
    Loader {
        id: formationLoader
        objectName: "formationLoader"
        anchors.fill: parent
        property var bridge: root.bridge
        active: root.bridge.syncMode === "word_synced"
        visible: active
        source: active ? root.formationSource(root.bridge.lyricFormation) : ""
        onLoaded: {
            if (item) {
                item.bridge = root.bridge
            }
        }
    }

    // LINE-SYNCED / PLAIN FALLBACK: Never pretends individual words are synchronized
    Column {
        anchors.centerIn: parent
        width: Math.min(parent.width, 1180)
        spacing: Math.max(24, root.height * 0.08)
        visible: root.bridge.syncMode !== "word_synced"

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: root.bridge.prevLineText
            color: "#E8ECF4"
            font.family: "Segoe UI"
            font.pixelSize: Math.max(15, Math.min(24, root.Window.height * 0.022))
            opacity: text.length > 0 ? 0.44 : 0.0
            Behavior on opacity { NumberAnimation { duration: 240 } }
        }

        Item {
            width: parent.width
            height: lineText.implicitHeight

            Text {
                x: 0
                y: 2
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: root.bridge.currentLineText
                color: Qt.rgba(0, 0, 0, 0.52)
                font.family: "Segoe UI Variable"
                font.pixelSize: Math.max(26, Math.min(52, root.Window.height * 0.045))
                font.weight: Font.Bold
                opacity: text.length > 0 ? 1.0 : 0.0
            }

            Text {
                id: lineText
                width: parent.width
                horizontalAlignment: Text.AlignHCenter
                wrapMode: Text.WordWrap
                text: root.bridge.currentLineText
                color: "#FFFFFF"
                font.family: "Segoe UI Variable"
                font.pixelSize: Math.max(26, Math.min(52, root.Window.height * 0.045))
                font.weight: Font.Bold
                opacity: text.length > 0 ? 0.96 : 0.0
                Behavior on opacity { NumberAnimation { duration: 220 } }
            }
        }

        Text {
            width: parent.width
            horizontalAlignment: Text.AlignHCenter
            wrapMode: Text.WordWrap
            text: root.bridge.nextLineText
            color: "#E8ECF4"
            font.family: "Segoe UI"
            font.pixelSize: Math.max(15, Math.min(24, root.Window.height * 0.022))
            opacity: text.length > 0 ? 0.46 : 0.0
            Behavior on opacity { NumberAnimation { duration: 240 } }
        }
    }
}
