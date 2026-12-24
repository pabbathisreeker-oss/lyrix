import QtQuick
import QtQuick.Effects

Item {
    id: root
    required property var bridge
    clip: true

    property string currentUrl: ""
    property bool showingA: true

    Connections {
        target: root.bridge
        function onArtworkChanged() {
            root.syncArtwork()
        }
    }

    function syncArtwork() {
        var nextUrl = root.bridge.hasArtwork ? root.bridge.bgArtworkUrl : ""
        if (nextUrl === currentUrl)
            return
        currentUrl = nextUrl
        if (nextUrl.length === 0)
            return
        if (showingA) {
            sourceArtB.source = nextUrl
            showingA = false
        } else {
            sourceArtA.source = nextUrl
            showingA = true
        }
    }

    Component.onCompleted: syncArtwork()

    // Fallback backdrop when no album art is available
    Rectangle {
        anchors.fill: parent
        visible: !root.bridge.hasArtwork
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0C0E14" }
            GradientStop { position: 0.5; color: "#1C1838" }
            GradientStop { position: 1.0; color: "#0A0C12" }
        }
    }

    Image {
        id: sourceArtA
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: true
        visible: false
    }

    Image {
        id: sourceArtB
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: true
        visible: false
    }

    MultiEffect {
        anchors.fill: parent
        source: sourceArtA
        blurEnabled: true
        blur: Math.max(0.0, Math.min(1.0, root.bridge.blurIntensity))
        blurMax: 64
        saturation: root.bridge.saturation - 1.0
        autoPaddingEnabled: false
        opacity: (root.bridge.hasArtwork && root.showingA) ? 1.0 : 0.0
        visible: opacity > 0.01
        Behavior on opacity {
            NumberAnimation { duration: 600; easing.type: Easing.InOutQuad }
        }
    }

    MultiEffect {
        anchors.fill: parent
        source: sourceArtB
        blurEnabled: true
        blur: Math.max(0.0, Math.min(1.0, root.bridge.blurIntensity))
        blurMax: 64
        saturation: root.bridge.saturation - 1.0
        autoPaddingEnabled: false
        opacity: (root.bridge.hasArtwork && !root.showingA) ? 1.0 : 0.0
        visible: opacity > 0.01
        Behavior on opacity {
            NumberAnimation { duration: 600; easing.type: Easing.InOutQuad }
        }
    }

    // Adjustable dark scrim so clock and lyrics stay razor-sharp
    Rectangle {
        anchors.fill: parent
        color: Qt.rgba(0.03, 0.04, 0.07, root.bridge.darkOverlayOpacity)
    }
}
