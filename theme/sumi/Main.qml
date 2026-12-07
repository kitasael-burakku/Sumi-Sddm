import QtQuick
import QtQuick.Window
import "components"

/*
 * Punto de entrada para SDDM (MainScript). Sólo traduce el contexto del greeter a las propiedades
 * de Greeter.qml; toda la lógica vive allí y se prueba con objetos simulados.
 *
 * Propiedades de contexto de sddm-greeter-qt6 0.21 (verificadas en el binario): sddm, userModel,
 * sessionModel, screenModel, keyboard, config, primaryScreen. Se comprueban con `typeof` para que
 * el tema cargue también fuera de SDDM (qml, herramientas) sin errores de referencia.
 */
Item {
    id: root

    // SDDM ajusta la raíz al tamaño de cada pantalla; esto sólo vale fuera de SDDM.
    width: 1280
    height: 800

    Greeter {
        anchors.fill: parent
        focus: true
        users: typeof userModel !== "undefined" ? userModel : null
        sessions: typeof sessionModel !== "undefined" ? sessionModel : null
        backend: typeof sddm !== "undefined" ? sddm : null
        keyboardState: typeof keyboard !== "undefined" ? keyboard : null
        cfg: typeof config !== "undefined" ? config : null
        // SDDM fija `primaryScreen` al crear la vista y no lo actualiza nunca (GreeterApp.cpp de 0.21). Si la
        // principal cambia en caliente (una salida que se apaga y vuelve), dos vistas podían creerse principales y
        // quitarse el teclado una a otra. Qt mantiene la principal la primera de su lista de pantallas.
        // qmllint disable missing-property
        primary: {
            const screens = Qt.application.screens;  // existe en ejecución (QQuickApplication); qmllint no lo conoce
            if (Screen.name && screens.length > 0)
                return screens[0].name === Screen.name;
            return typeof primaryScreen !== "undefined" ? !!primaryScreen : true;
        }
        // qmllint enable missing-property
    }
}
