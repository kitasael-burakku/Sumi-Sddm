import QtQuick

/**
 * The mark of what is chosen, as a drop that slides from the old choice to the new one: its leading edge goes first and
 * the trailing one catches up, so it stretches on the way. Going back is the same movement in reverse.
 * It only travels when `key` changes; when the layout moves its target, it stays glued to it.
 */
Rectangle {
    id: root

    property var key
    property real from: 0
    property real to: 0
    property bool vertical: false

    property real start: 0
    property real end: 0
    property var settledKey

    function settle() {
        const travels = settledKey !== undefined && settledKey !== key && end > start && Tones.motion;
        settledKey = key;
        if (!travels && !startMove.running && !endMove.running) {
            start = from;
            end = to;
            return;
        }
        const forward = from >= start;
        startMove.duration = Tones.flowDuration * (forward ? 1 : 0.6);
        endMove.duration = Tones.flowDuration * (forward ? 0.6 : 1);
        startMove.to = from;
        endMove.to = to;
        startMove.restart();
        endMove.restart();
    }
    onKeyChanged: Qt.callLater(settle)
    onFromChanged: Qt.callLater(settle)
    onToChanged: Qt.callLater(settle)

    x: vertical ? 0 : start
    y: vertical ? start : 0
    width: vertical ? (parent ? parent.width : 0) : end - start
    height: vertical ? end - start : (parent ? parent.height : 0)
    radius: Tones.controlRadius

    NumberAnimation { id: startMove; target: root; property: "start"; easing.type: Tones.flowEasing }
    NumberAnimation { id: endMove; target: root; property: "end"; easing.type: Tones.flowEasing }
}
