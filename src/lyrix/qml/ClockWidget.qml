import QtQuick

Item {
    id: root
    required property var bridge

    implicitWidth: col.implicitWidth
    implicitHeight: col.implicitHeight

    property string timeText: ""
    property string dateText: ""

    function refreshClock() {
        var now = new Date()
        var hours = now.getHours() % 12
        if (hours === 0) hours = 12
        var mins = now.getMinutes()
        timeText = hours + ":" + (mins < 10 ? "0" + mins : "" + mins)
        dateText = Qt.formatDate(now, "ddd MMM d")
    }

    Component.onCompleted: refreshClock()

    Timer {
        interval: 1000
        running: root.visible
        repeat: true
        onTriggered: root.refreshClock()
    }

    Column {
        id: col
        anchors.horizontalCenter: parent.horizontalCenter
        spacing: -4

        // Date sits compactly ABOVE the clock, matching the reference reel
        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.bridge.showDate
            width: dateLabel.implicitWidth
            height: dateLabel.implicitHeight

            Text {
                x: 0
                y: 1
                text: root.dateText
                color: Qt.rgba(0, 0, 0, 0.48)
                font.family: "Segoe UI"
                font.pixelSize: Math.max(15, Math.min(24, root.Window.height * 0.023))
                font.weight: Font.DemiBold
                font.letterSpacing: 0.4
            }

            Text {
                id: dateLabel
                text: root.dateText
                color: "#F6F8FC"
                font.family: "Segoe UI"
                font.pixelSize: Math.max(15, Math.min(24, root.Window.height * 0.023))
                font.weight: Font.DemiBold
                font.letterSpacing: 0.4
                opacity: 0.92
            }
        }

        // Large bold palette-tinted digital clock directly underneath date
        Item {
            anchors.horizontalCenter: parent.horizontalCenter
            visible: root.bridge.showClock
            width: clockLabel.implicitWidth
            height: clockLabel.implicitHeight

            Text {
                x: 0
                y: 3
                text: root.timeText
                color: Qt.rgba(0, 0, 0, 0.42)
                font.family: "Segoe UI Variable"
                font.pixelSize: Math.max(76, Math.min(148, root.Window.height * 0.145))
                font.weight: Font.Bold
                font.letterSpacing: -3.0
            }

            Text {
                id: clockLabel
                text: root.timeText
                color: root.bridge.clockTintColor
                font.family: "Segoe UI Variable"
                font.pixelSize: Math.max(76, Math.min(148, root.Window.height * 0.145))
                font.weight: Font.Bold
                font.letterSpacing: -3.0
                opacity: 0.94
                Behavior on color { ColorAnimation { duration: 700 } }
            }
        }
    }
}
