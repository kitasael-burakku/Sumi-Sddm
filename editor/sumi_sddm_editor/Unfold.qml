import QtQuick

// How a menu comes and goes: `enter: Unfold {}` and `exit: Unfold { leaving: true }` are one movement and its exact reverse
// (same properties, same time, and a curve that reads the same backwards).
Transition {
    id: root

    property bool leaving: false

    ParallelAnimation {
        NumberAnimation {
            property: "opacity"
            from: root.leaving ? 1 : 0
            to: root.leaving ? 0 : 1
            duration: Tones.overlayDuration
            easing.type: Tones.flowEasing
        }
        NumberAnimation {
            property: "scale"
            from: root.leaving ? 1 : 0.92
            to: root.leaving ? 0.92 : 1
            duration: Tones.overlayDuration
            easing.type: Tones.flowEasing
        }
    }
}
