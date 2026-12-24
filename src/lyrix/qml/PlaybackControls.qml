import QtQuick

// Left-center vertical floating glass playback pill matching the reference reel
Rectangle {
    id: root
    required property var bridge

    implicitWidth: 48
    implicitHeight: col.implicitHeight + 16
    radius: 24
    color: "transparent"
    border.color: Qt.rgba(1, 1, 1, 0.34)
    border.width: 1

    gradient: Gradient {
        GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.22) }
        GradientStop { position: 0.5; color: Qt.rgba(1, 1, 1, 0.10) }
        GradientStop { position: 1.0; color: Qt.rgba(0.08, 0.10, 0.15, 0.24) }
    }

    Column {
        id: col
        anchors.centerIn: parent
        spacing: 8

        // Previous track (monochrome icon via Segoe Fluent Icons / fallback)
        Rectangle {
            width: 34
            height: 34
            radius: 17
            anchors.horizontalCenter: parent.horizontalCenter
            color: prevMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.18) : "transparent"

            Text {
                anchors.centerIn: parent
                text: "\uE892"
                font.family: "Segoe Fluent Icons"
                color: "#FFFFFF"
                font.pixelSize: 13
                opacity: 0.92
            }

            MouseArea {
                id: prevMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.bridge.skipPrevious()
            }
        }

        // Prominent circular frosted-glass Play / Pause button
        Rectangle {
            width: 36
            height: 36
            radius: 18
            anchors.horizontalCenter: parent.horizontalCenter
            color: playMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.36) : Qt.rgba(1, 1, 1, 0.22)
            border.color: playMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.72) : Qt.rgba(1, 1, 1, 0.48)
            border.width: 1
            Behavior on color { ColorAnimation { duration: 150 } }

            Text {
                anchors.centerIn: parent
                text: root.bridge.isPlaying ? "\uE769" : "\uE768"
                font.family: "Segoe Fluent Icons"
                color: "#FFFFFF"
                font.pixelSize: 12
            }

            MouseArea {
                id: playMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.bridge.togglePlayPause()
            }
        }

        // Next track
        Rectangle {
            width: 34
            height: 34
            radius: 17
            anchors.horizontalCenter: parent.horizontalCenter
            color: nextMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.18) : "transparent"

            Text {
                anchors.centerIn: parent
                text: "\uE893"
                font.family: "Segoe Fluent Icons"
                color: "#FFFFFF"
                font.pixelSize: 13
                opacity: 0.92
            }

            MouseArea {
                id: nextMouse
                anchors.fill: parent
                hoverEnabled: true
                cursorShape: Qt.PointingHandCursor
                onClicked: root.bridge.skipNext()
            }
        }
    }
}
