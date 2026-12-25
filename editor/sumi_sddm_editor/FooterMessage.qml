import QtQuick
import QtQuick.Controls
import QtQuick.Layouts

// The footer's message: the footer swells to make room for it and drains when it goes, both the same way. `text` is the
// message right now; while the row leaves, it keeps showing the last one, so what leaves is what came in.
Item {
    id: root

    property string text: ""
    property bool isError: false
    signal dismissed()

    property string heldText: ""
    property bool heldError: false
    property real reveal: text !== "" ? 1 : 0
    Behavior on reveal { NumberAnimation { duration: Tones.flowDuration; easing.type: Tones.flowEasing } }

    function hold() {
        if (text === "") return;
        heldText = text;
        heldError = isError;
    }
    onTextChanged: hold()
    onIsErrorChanged: hold()
    Component.onCompleted: hold()

    visible: reveal > 0.001
    implicitHeight: (row.implicitHeight + Tones.space1) * reveal
    opacity: reveal
    clip: reveal < 1
    Accessible.role: Accessible.AlertMessage
    Accessible.name: text

    RowLayout {
        id: row
        width: parent.width
        y: Tones.space1
        spacing: Tones.space2
        SettingsIcon {
            name: root.heldError ? "alert" : "check"
            color: root.heldError ? Tones.error : Tones.textSecondary
            // junto a la primera línea
            Layout.alignment: label.lineCount > 1 ? Qt.AlignTop : Qt.AlignVCenter
            Layout.topMargin: label.lineCount > 1 ? Math.max(0, (metrics.height - height) / 2) : 0
        }
        FontMetrics { id: metrics; font: label.font }
        Label {
            id: label
            text: root.heldText
            color: root.heldError ? Tones.error : Tones.textPrimary
            wrapMode: Text.Wrap
            maximumLineCount: 3
            elide: Text.ElideRight
            Layout.fillWidth: true
            Layout.minimumWidth: 0
            Accessible.ignored: true
            ToolTip.visible: hover.hovered && truncated
            ToolTip.text: text
            HoverHandler { id: hover }
        }
        ActionButton {
            objectName: "dismiss"
            enabled: root.text !== ""
            glyph: "close"
            flat: true
            Accessible.name: "Dismiss message"
            onClicked: root.dismissed()
        }
    }
}
