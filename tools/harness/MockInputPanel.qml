import QtQuick

/*
 * Doble de VirtualKeyboard.qml (InputPanel de Qt) para probar la disposición sin el módulo ni QT_IM_MODULE:
 * misma interfaz (`requested`, `usable`) y la misma proporción que el estilo por defecto de Qt (2560×800).
 */
Rectangle {
    property bool requested: false
    property bool usable: true
    readonly property Item focusDock: null
    visible: requested
    implicitHeight: Math.round(width / 3.2)
    color: "#202020"
}
