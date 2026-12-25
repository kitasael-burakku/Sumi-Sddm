import QtQuick
import QtQuick.Shapes

// The app's mark, the settings and their preview: the same geometry and colours as editor/icon.svg, drawn here because
// loading an SVG would need the optional qt6-svg. Both tones are Minimaru's teal and stay the same in light and dark.
Item {
    id: root

    property real size: 32

    implicitWidth: size
    implicitHeight: size

    Shape {
        width: 100
        height: 100
        scale: root.size / 100
        transformOrigin: Item.TopLeft
        preferredRendererType: Shape.CurveRenderer
        ShapePath {
            strokeColor: "transparent"
            strokeWidth: 0
            fillColor: "#256565"
            PathSvg { path: "M12 28 Q12 14 26 14 H74 Q88 14 88 28 V35 H62 Q45 35 45 52 V86 H26 Q12 86 12 72Z" }
        }
        ShapePath {
            strokeColor: "transparent"
            strokeWidth: 0
            fillColor: "#90cece"
            PathRectangle { x: 54; y: 44; width: 34; height: 42; radius: 12 }
        }
    }
}
