import QtQuick

Item {
    id: root
    required property var bridge
    clip: true

    ArtworkBackground {
        anchors.fill: parent
        bridge: root.bridge
        z: root.bridge.backgroundMode === "full_artwork" ? 2 : 1
        opacity: root.bridge.backgroundMode === "full_artwork" ? 1.0 : 0.0
        visible: opacity > 0.01
        Behavior on opacity {
            NumberAnimation { duration: 450; easing.type: Easing.InOutCubic }
        }
    }

    BlurredBackground {
        anchors.fill: parent
        bridge: root.bridge
        z: root.bridge.backgroundMode === "blurred_artwork" ? 2 : 1
        opacity: root.bridge.backgroundMode === "blurred_artwork" ? 1.0 : 0.0
        visible: opacity > 0.01
        Behavior on opacity {
            NumberAnimation { duration: 450; easing.type: Easing.InOutCubic }
        }
    }

    DynamicBackground {
        anchors.fill: parent
        bridge: root.bridge
        z: root.bridge.backgroundMode === "dynamic_artwork" ? 2 : 1
        opacity: root.bridge.backgroundMode === "dynamic_artwork" ? 1.0 : 0.0
        visible: opacity > 0.01
        Behavior on opacity {
            NumberAnimation { duration: 450; easing.type: Easing.InOutCubic }
        }
    }
}
