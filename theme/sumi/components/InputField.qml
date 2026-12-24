import QtQuick

/*
 * Campo de texto en placa: icono a la izquierda, texto, y elementos opcionales a la derecha
 * (hijos por defecto: indicador de mayúsculas, botón de enviar…).
 *
 * Con `secret: true` es un campo de contraseña: eco con puntos, sin selección con el ratón, sin
 * copiar (TextInput no copia en modo contraseña), pistas de dato sensible para el método de
 * entrada, y `wipe()` asigna `text = ""`, que además vacía el historial de deshacer (`clear()`
 * lo dejaría disponible: comprobado en Qt 6.12, ver tests/qml/tst_greeter.qml).
 */
FocusScope {
    id: root

    required property Style style
    property string placeholder: ""
    property string icon: ""
    property bool secret: false
    property bool readOnly: false
    property Item virtualKeyboardDock: null
    property alias input: field
    property alias text: field.text
    default property alias trailing: trail.data

    signal accepted
    signal escaped

    function wipe() {
        field.text = "";
    }

    implicitWidth: style.px(300)
    implicitHeight: style.px(46)
    activeFocusOnTab: false

    Rectangle {
        id: bg
        anchors.fill: parent
        radius: root.style.plateRadius
        color: hover.hovered && !field.activeFocus ? root.style.fieldHover : root.style.field
        border.width: Math.max(1, root.style.px(field.activeFocus ? 1.5 : 1))
        border.color: field.activeFocus ? root.style.focusRing : hover.hovered ? root.style.lineStrong : root.style.line
        Behavior on color {
            ColorAnimation {
                duration: root.style.dur(120)
            }
        }
    }

    HoverHandler {
        id: hover
        cursorShape: Qt.IBeamCursor
    }

    Icon {
        id: lead
        visible: root.icon !== ""
        name: root.icon
        size: root.style.px(17)
        color: root.style.textDim
        anchors.left: parent.left
        anchors.leftMargin: root.style.px(14)
        anchors.verticalCenter: parent.verticalCenter
    }

    TextInput {
        id: field
        readonly property Item virtualKeyboardDock: root.virtualKeyboardDock
        focus: true
        activeFocusOnTab: true
        anchors.left: lead.visible ? lead.right : parent.left
        anchors.leftMargin: lead.visible ? root.style.px(10) : root.style.px(16)
        anchors.right: trail.left
        anchors.rightMargin: root.style.px(8)
        anchors.verticalCenter: parent.verticalCenter
        clip: true
        readOnly: root.readOnly
        color: root.style.text
        selectionColor: root.style.accent
        selectedTextColor: root.style.inkOnFill
        font.family: root.style.fontFamily
        font.pixelSize: root.style.fs(15)
        font.letterSpacing: root.secret && text.length > 0 ? root.style.px(1.5) : 0
        echoMode: root.secret ? TextInput.Password : TextInput.Normal
        passwordCharacter: "•"
        passwordMaskDelay: 0
        selectByMouse: !root.secret
        maximumLength: 512
        inputMethodHints: root.secret
            ? (Qt.ImhSensitiveData | Qt.ImhHiddenText | Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase)
            : (Qt.ImhNoPredictiveText | Qt.ImhNoAutoUppercase | Qt.ImhPreferLowercase)
        onAccepted: root.accepted()
        Keys.onEscapePressed: event => {
            root.escaped();
            event.accepted = true;
        }

        // Con passwordEdit, Qt devuelve siempre un nombre vacío (para no filtrar nada): la etiqueta del campo de
        // contraseña llega por la descripción y por la relación «labelled by» con su texto de marcador.
        Accessible.role: Accessible.EditableText
        Accessible.name: root.placeholder
        Accessible.description: root.placeholder
        Accessible.passwordEdit: root.secret
        Accessible.labelledBy: hint

        Text {
            id: hint
            Accessible.role: Accessible.StaticText
            Accessible.name: root.placeholder
            anchors.fill: parent
            verticalAlignment: Text.AlignVCenter
            visible: field.text.length === 0 && field.preeditText.length === 0
            text: root.placeholder
            color: root.style.textFaint
            font: field.font
            elide: Text.ElideRight
        }
    }

    Row {
        id: trail
        anchors.right: parent.right
        anchors.rightMargin: root.style.px(7)
        anchors.verticalCenter: parent.verticalCenter
        spacing: root.style.px(6)
    }
}
