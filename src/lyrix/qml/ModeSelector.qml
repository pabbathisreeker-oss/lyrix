import QtQuick

Rectangle {
    id: root
    required property var bridge

    readonly property var modes: [
        { id: "full_artwork", label: "Full" },
        { id: "blurred_artwork", label: "Blurred" },
        { id: "dynamic_artwork", label: "Dynamic" }
    ]

    implicitWidth: row.implicitWidth + 10
    implicitHeight: 38
    radius: 19
    color: "transparent"
    border.color: Qt.rgba(1, 1, 1, 0.32)
    border.width: 1

    gradient: Gradient {
        GradientStop { position: 0.0; color: Qt.rgba(1, 1, 1, 0.20) }
        GradientStop { position: 1.0; color: Qt.rgba(0.08, 0.10, 0.15, 0.24) }
    }

    Row {
        id: row
        anchors.centerIn: parent
        spacing: 4

        Repeater {
            model: root.modes
            delegate: Rectangle {
                required property var modelData
                readonly property bool isActive: root.bridge.backgroundMode === modelData.id
                width: 78
                height: 30
                radius: 15
                color: isActive
                       ? Qt.rgba(1, 1, 1, 0.26)
                       : (tabMouse.containsMouse ? Qt.rgba(1, 1, 1, 0.14) : "transparent")
                border.color: isActive ? Qt.rgba(1, 1, 1, 0.48) : "transparent"
                border.width: 1
                Behavior on color { ColorAnimation { duration: 160 } }

                Text {
                    anchors.centerIn: parent
                    text: modelData.label
                    color: isActive ? "#FFFFFF" : Qt.rgba(1, 1, 1, 0.78)
                    font.family: "Segoe UI"
                    font.pixelSize: 12
                    font.weight: isActive ? Font.DemiBold : Font.Normal
                }

                MouseArea {
                    id: tabMouse
                    anchors.fill: parent
                    hoverEnabled: true
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.bridge.setBackgroundMode(modelData.id)
                }
            }
        }
    }
}
