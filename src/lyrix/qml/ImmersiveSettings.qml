import QtQuick
import QtQuick.Controls

Rectangle {
    id: root
    required property var bridge

    width: 288
    height: Math.min(col.implicitHeight + 36, 560)
    radius: 16
    color: Qt.rgba(0.08, 0.10, 0.15, 0.62)
    border.color: Qt.rgba(1, 1, 1, 0.28)
    border.width: 1
    clip: true

    Flickable {
        anchors.fill: parent
        anchors.margins: 18
        contentWidth: width
        contentHeight: col.implicitHeight
        boundsBehavior: Flickable.StopAtBounds

        Column {
            id: col
            width: parent.width
            spacing: 12

        Text {
            text: "Immersive Settings"
            color: root.bridge.foregroundColor
            font.family: "Segoe UI"
            font.pixelSize: 14
            font.weight: Font.DemiBold
        }

        Column {
            width: parent.width
            spacing: 4
            Text {
                text: "Blur Intensity (" + Math.round(root.bridge.blurIntensity * 100) + "%)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 12
            }
            Slider {
                width: parent.width
                from: 0.0
                to: 1.0
                value: root.bridge.blurIntensity
                onMoved: root.bridge.setBlurIntensity(value)
            }
        }

        Column {
            width: parent.width
            spacing: 4
            Text {
                text: "Dark Overlay (" + Math.round(root.bridge.darkOverlayOpacity * 100) + "%)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 12
            }
            Slider {
                width: parent.width
                from: 0.0
                to: 0.85
                value: root.bridge.darkOverlayOpacity
                onMoved: root.bridge.setDarkOverlayOpacity(value)
            }
        }

        Column {
            width: parent.width
            spacing: 4
            Text {
                text: "Glow Intensity (" + Math.round(root.bridge.glowIntensity * 100) + "%)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 12
            }
            Slider {
                width: parent.width
                from: 0.0
                to: 1.0
                value: root.bridge.glowIntensity
                onMoved: root.bridge.setGlowIntensity(value)
            }
        }

        Row {
            spacing: 8
            CheckBox {
                id: animCheck
                checked: root.bridge.animationsEnabled
                onToggled: root.bridge.setAnimationsEnabled(checked)
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: "Enable animations"
                color: root.bridge.foregroundColor
                font.pixelSize: 12
                anchors.verticalCenter: parent.verticalCenter
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        animCheck.checked = !animCheck.checked
                        root.bridge.setAnimationsEnabled(animCheck.checked)
                    }
                }
            }
        }

        Rectangle {
            width: parent.width
            height: 1
            color: Qt.rgba(1, 1, 1, 0.12)
        }

        Row {
            spacing: 8
            CheckBox {
                id: edgeGlowCheck
                checked: root.bridge.edgeGlowEnabled
                onToggled: root.bridge.setEdgeGlowEnabled(checked)
                anchors.verticalCenter: parent.verticalCenter
            }
            Text {
                text: "Ambient Edge Glow"
                color: root.bridge.foregroundColor
                font.pixelSize: 12
                font.weight: Font.DemiBold
                anchors.verticalCenter: parent.verticalCenter
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        edgeGlowCheck.checked = !edgeGlowCheck.checked
                        root.bridge.setEdgeGlowEnabled(edgeGlowCheck.checked)
                    }
                }
            }
        }

        Column {
            width: parent.width
            spacing: 3
            visible: root.bridge.edgeGlowEnabled
            Text {
                text: "Edge Glow Intensity (" + Math.round(root.bridge.edgeGlowIntensity * 100) + "%)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 11
            }
            Slider {
                width: parent.width
                from: 0.0
                to: 1.0
                value: root.bridge.edgeGlowIntensity
                onMoved: root.bridge.setEdgeGlowIntensity(value)
            }
        }

        Column {
            width: parent.width
            spacing: 3
            visible: root.bridge.edgeGlowEnabled
            Text {
                text: "Flow Speed (" + root.bridge.edgeGlowSpeed.toFixed(1) + "×)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 11
            }
            Slider {
                width: parent.width
                from: 0.2
                to: 3.0
                value: root.bridge.edgeGlowSpeed
                onMoved: root.bridge.setEdgeGlowSpeed(value)
            }
        }

        Column {
            width: parent.width
            spacing: 3
            visible: root.bridge.edgeGlowEnabled
            Text {
                text: "Thickness (" + root.bridge.edgeGlowThickness + " px)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 11
            }
            Slider {
                width: parent.width
                from: 4
                to: 48
                stepSize: 1
                value: root.bridge.edgeGlowThickness
                onMoved: root.bridge.setEdgeGlowThickness(value)
            }
        }

        Column {
            width: parent.width
            spacing: 3
            visible: root.bridge.edgeGlowEnabled
            Text {
                text: "Edge Glow Opacity (" + Math.round(root.bridge.edgeGlowOpacity * 100) + "%)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 11
            }
            Slider {
                width: parent.width
                from: 0.0
                to: 1.0
                value: root.bridge.edgeGlowOpacity
                onMoved: root.bridge.setEdgeGlowOpacity(value)
            }
        }

        Rectangle {
            width: parent.width
            height: 1
            color: Qt.rgba(1, 1, 1, 0.12)
        }

        Text {
            text: "Lyric Formation"
            color: root.bridge.foregroundColor
            font.pixelSize: 12
            font.weight: Font.DemiBold
        }

        Flow {
            width: parent.width
            spacing: 5
            Repeater {
                model: [
                    { id: "constellation", label: "Constellation" },
                    { id: "orbit", label: "Orbit" },
                    { id: "galaxy_spiral", label: "Spiral" },
                    { id: "waveform", label: "Wave" },
                    { id: "aurora", label: "Aurora" },
                    { id: "bloom", label: "Bloom" },
                    { id: "echo_trail", label: "Echo" },
                    { id: "meteor", label: "Meteor" }
                ]
                delegate: Rectangle {
                    required property var modelData
                    readonly property bool isSel: root.bridge.lyricFormation === modelData.id
                    width: chipLbl.implicitWidth + 14
                    height: 24
                    radius: 12
                    color: isSel ? Qt.rgba(1, 1, 1, 0.28) : Qt.rgba(1, 1, 1, 0.10)
                    border.color: isSel ? Qt.rgba(1, 1, 1, 0.65) : Qt.rgba(1, 1, 1, 0.20)
                    border.width: 1
                    Text {
                        id: chipLbl
                        anchors.centerIn: parent
                        text: modelData.label
                        color: "#FFFFFF"
                        font.pixelSize: 10
                        font.weight: isSel ? Font.DemiBold : Font.Normal
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.bridge.setLyricFormation(modelData.id)
                    }
                }
            }
        }

        Column {
            width: parent.width
            spacing: 3
            Text {
                text: "Formation Intensity (" + Math.round(root.bridge.formationIntensity * 100) + "%)"
                color: root.bridge.secondaryForegroundColor
                font.pixelSize: 11
            }
            Slider {
                width: parent.width
                from: 0.2
                to: 1.5
                value: root.bridge.formationIntensity
                onMoved: root.bridge.setFormationIntensity(value)
            }
        }
        }
    }
}
