import QtQuick

// Minimal unobtrusive bottom-center track caption preserving clean full-bleed art
Item {
    id: root
    required property var bridge

    implicitWidth: row.implicitWidth
    implicitHeight: row.implicitHeight

    Row {
        id: row
        spacing: 10
        anchors.centerIn: parent

        Rectangle {
            width: 24
            height: 24
            radius: 6
            anchors.verticalCenter: parent.verticalCenter
            color: Qt.rgba(1, 1, 1, 0.12)
            border.color: Qt.rgba(1, 1, 1, 0.22)
            border.width: 1
            clip: true
            visible: root.bridge.hasArtwork

            Image {
                anchors.fill: parent
                source: root.bridge.fullArtworkUrl
                fillMode: Image.PreserveAspectCrop
                asynchronous: true
                cache: true
            }
        }

        Text {
            anchors.verticalCenter: parent.verticalCenter
            text: root.bridge.trackTitle + (root.bridge.trackArtist.length > 0 ? "  ·  " + root.bridge.trackArtist : "")
            color: Qt.rgba(1, 1, 1, 0.72)
            font.family: "Segoe UI"
            font.pixelSize: Math.max(12, Math.min(15, root.Window.height * 0.015))
            font.weight: Font.Medium
            elide: Text.ElideRight
            width: Math.min(implicitWidth, 600)
        }
    }
}
