import QtQuick

Item {
    id: root
    required property var bridge
    clip: true

    property string currentUrl: ""
    property bool showingA: true
    property real zoomScale: 1.02

    Connections {
        target: root.bridge
        function onArtworkChanged() {
            root.syncArtwork()
        }
    }

    function syncArtwork() {
        var nextUrl = root.bridge.hasArtwork ? root.bridge.fullArtworkUrl : ""
        if (nextUrl === currentUrl)
            return
        var wasEmpty = (currentUrl.length === 0)
        currentUrl = nextUrl
        if (nextUrl.length === 0)
            return
        if (wasEmpty) {
            artImgA.source = nextUrl
            showingA = true
            return
        }
        if (showingA) {
            artImgB.source = nextUrl
            showingA = false
        } else {
            artImgA.source = nextUrl
            showingA = true
        }
    }

    Component.onCompleted: syncArtwork()

    SequentialAnimation on zoomScale {
        running: root.visible && root.bridge.animationsEnabled && root.bridge.isPlaying && root.bridge.hasArtwork
        loops: Animation.Infinite
        NumberAnimation { to: 1.08; duration: 15000; easing.type: Easing.InOutSine }
        NumberAnimation { to: 1.02; duration: 15000; easing.type: Easing.InOutSine }
    }

    // Fallback dark gradient when artwork is unavailable
    Rectangle {
        anchors.fill: parent
        visible: !root.bridge.hasArtwork
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#0D1018" }
            GradientStop { position: 0.55; color: "#191632" }
            GradientStop { position: 1.0; color: "#0A0C12" }
        }
    }

    // Double-buffered sharp full-resolution artwork (no blur applied)
    Image {
        id: artImgA
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: false
        cache: true
        smooth: true
        transformOrigin: Item.Center
        scale: root.zoomScale
        opacity: (root.bridge.hasArtwork && root.showingA) ? 1.0 : 0.0
        Behavior on opacity {
            NumberAnimation { duration: 600; easing.type: Easing.InOutQuad }
        }
    }

    Image {
        id: artImgB
        anchors.fill: parent
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        cache: true
        smooth: true
        transformOrigin: Item.Center
        scale: root.zoomScale
        opacity: (root.bridge.hasArtwork && !root.showingA) ? 1.0 : 0.0
        Behavior on opacity {
            NumberAnimation { duration: 600; easing.type: Easing.InOutQuad }
        }
    }

    // Light cinematic vignette preserving full artwork vibrancy while keeping text sharp
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: 0.0; color: Qt.rgba(0.02, 0.02, 0.04, 0.36) }
            GradientStop { position: 0.48; color: Qt.rgba(0.02, 0.02, 0.04, 0.14) }
            GradientStop { position: 1.0; color: Qt.rgba(0.02, 0.02, 0.04, 0.54) }
        }
    }
}
