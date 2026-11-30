import QtQuick
import QtQuick.VirtualKeyboard

/*
 * Teclado virtual de Qt dentro de la escena (fase D.1). OPCIONAL: Greeter.qml lo crea con `Qt.createComponent`, que
 * falla en silencio si falta el módulo QtQuick.VirtualKeyboard (paquete qt6-virtualkeyboard): sin errores en el
 * registro, sin botón, y el greeter funciona igual. Por eso ningún otro archivo del tema importa el módulo.
 * SDDM ejecuta cada vista en su propio motor QML. Sólo la vista principal crea este panel, que sigue al campo
 * enfocado incluso cuando éste pertenece a otro motor. Importar InputContext allí crearía otro contexto de Qt.
 *
 * Tenerlo en la escena es además lo que impide que Qt abra su propio teclado de escritorio (DesktopInputPanel) en una
 * ventana aparte cada vez que un campo gana el foco, que es lo que pasaba con `InputMethod=qtvirtualkeyboard` en el
 * greeter X11 (fase D, D2-1). Breeze hace lo mismo.
 *
 * Sólo escribe cuando el contexto de entrada de Qt es el del teclado virtual (SDDM exporta
 * `QT_IM_MODULE=qtvirtualkeyboard` si `InputMethod=qtvirtualkeyboard`). Con `InputMethod` vacío, ibus, compose o el
 * greeter Wayland, el contexto es otro: `InputContext.inputItem` nunca recibe el objeto con el foco, `usable` sigue
 * en false y el greeter no ofrece el botón.
 *
 * Contraseñas: el campo declara `ImhSensitiveData | ImhHiddenText | ImhNoPredictiveText` (sin predicción ni
 * diccionario de usuario), y Qt 6 no enseña la burbuja con la tecla pulsada si el campo oculta su texto. Este archivo
 * no lee ni registra lo que se escribe.
 */
InputPanel {
    id: panel

    /** El greeter lo quiere en pantalla (botón de Login Edge). Oculto por defecto. */
    property bool requested: false
    /** El contexto de entrada de Qt es el del teclado virtual. Una vez visto, no cambia (lo fija el entorno). */
    property bool usable: false
    /** Conserva la última vista al pasar de un campo a un control de la misma página. */
    property Item focusDock: null
    // El destino de InputContext es un QObject y sólo los campos de Sumi declaran este espacio.
    // qmllint disable missing-property
    readonly property Item inputDock: InputContext.inputItem?.virtualKeyboardDock ?? null
    // qmllint enable missing-property

    // Que se active al enfocar un campo (InputMethod.visible) no basta: además hay que pedirlo.
    active: requested && InputMethod.visible && inputDock !== null && inputDock === focusDock
    visible: requested

    onInputDockChanged: {
        if (inputDock) {
            usable = true;
            focusDock = inputDock;
        }
    }
}
