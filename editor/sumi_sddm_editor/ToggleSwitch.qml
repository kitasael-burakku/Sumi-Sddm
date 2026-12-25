import QtQuick
import QtQuick.Controls

// Switch recipe: a round track and a drop; off = left on a control fill, on = right on the accent. The drop stretches
// halfway across, the same in both directions.
Switch {
    id: root

    hoverEnabled: true
    implicitHeight: Tones.controlHeight
    padding: Tones.space1
    rightPadding: 0
    spacing: 0
    indicator: Rectangle {
        implicitWidth: 40
        implicitHeight: 22
        x: root.leftPadding
        y: (root.height - height) / 2
        radius: height / 2
        color: !root.enabled ? Tones.disabledSurface
            : root.checked ? (root.hovered ? Tones.accentHover : Tones.accent)
            : root.hovered ? Tones.hoverSurface : Tones.controlSurface
        border.width: Tones.stroke
        border.color: !root.enabled ? Tones.borderSubtle
            : root.checked ? Tones.accent : root.hovered ? Tones.borderHover : Tones.controlBorder
        Behavior on color { ColorAnimation { duration: Tones.hoverDuration; easing.type: Tones.easing } }

        Rectangle {
            property real travel: root.checked ? 1 : 0
            Behavior on travel { NumberAnimation { duration: Tones.overlayDuration; easing.type: Tones.flowEasing } }
            width: 14 + 24 * travel * (1 - travel)
            height: 14
            x: Tones.space1 + travel * (parent.width - width - 2 * Tones.space1)
            anchors.verticalCenter: parent.verticalCenter
            radius: height / 2
            color: !root.enabled ? Tones.textDisabled : root.checked ? Tones.textOnAccent : Tones.textSecondary
        }
        FocusRing { shown: root.visualFocus; corner: 11 }
    }
}
