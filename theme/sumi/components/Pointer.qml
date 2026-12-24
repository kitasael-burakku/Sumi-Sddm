import QtQuick
import QtQuick.Shapes

/*
 * Puntero dibujado en la escena, para greeters Wayland: según la tarjeta gráfica, weston no llega a enseñar el del
 * sistema. Con `active` lo oculta y pinta éste, así que nunca se ven dos. Va encima de todo: Qt usa el cursor
 * del elemento más alto bajo el puntero, y el de los botones y campos queda tapado.
 */
Item {
    id: root

    required property Style style
    property bool active: false

    anchors.fill: parent

    HoverHandler {
        id: hover
        enabled: root.active
        cursorShape: Qt.BlankCursor
    }

    Shape {
        objectName: "drawnPointer"
        visible: root.active && hover.hovered
        x: hover.point.position.x
        y: hover.point.position.y
        width: 12
        height: 19
        scale: Math.max(1, root.style.unit * 1.2)
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            fillColor: "white"
            strokeColor: "black"
            strokeWidth: 1.2
            joinStyle: ShapePath.RoundJoin
            PathSvg {
                path: "M0,0 L0,16 L4,12.5 L6.5,19 L9,18 L6.5,11.5 L11,11.5 Z"
            }
        }
    }
}
