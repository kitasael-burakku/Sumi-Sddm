import QtQuick
import QtQuick.Shapes

/*
 * Las ondas de Login Edge: tres capas detrás de la silueta, cada una con su contorno ondulado. Nacen y mueren en el
 * borde de la pantalla, así que Login Edge sigue pegado a él, y la silueta de encima no se mueve: el texto se lee igual.
 *
 * `agitate()` las aviva un momento (al escribir) y `hurry` las acelera (mientras SDDM responde), salvo con
 * `waveReact=false`. Con las animaciones apagadas, `waveSpeed=0` o el renderizador software se quedan quietas.
 */
Shape {
    id: root

    required property Style style
    property real radius: 22
    property real shoulder: 12
    property color tint: style.waveColor
    property bool hurry: false

    readonly property bool moving: style.animate && style.waveSpeed > 0 && !style.softwareRenderer && visible
    /** Tiempo de las ondas, en segundos a velocidad normal. */
    property real phase: 0
    /** 0 = en calma, 1 = recién agitadas. */
    property real energy: 0

    function agitate() {
        if (moving && style.waveReact)
            energy = Math.min(1, energy + 0.45);
    }

    FrameAnimation {
        property real pending: 0
        running: root.moving
        onTriggered: {
            // 60 veces por segundo bastan para un movimiento lento, también en un monitor de 200 Hz.
            pending += Math.min(frameTime, 0.1);
            if (pending < 1 / 63)
                return;
            root.energy = Math.max(0, root.energy - pending * 0.9);
            root.phase += pending * root.style.animationSpeed * root.style.waveSpeed * (1 + root.energy * 1.2 + (root.hurry ? 2 : 0));
            pending = 0;
        }
    }

    Behavior on tint {
        ColorAnimation {
            duration: root.style.dur(260)
        }
    }

    // ── Contorno ────────────────────────────────────────────────────────────────────────
    readonly property real sh: Math.max(0.01, Math.min(shoulder, width / 4, height / 2))
    readonly property real r: Math.max(0.01, Math.min(radius, height - sh, (width - 2 * sh) / 2))
    readonly property real bottomHalf: width / 2 - sh - r
    readonly property real corner: r * Math.PI / 2
    readonly property real flank: height - r - sh
    /** Largo desde el centro del borde inferior hasta el borde de la pantalla. */
    readonly property real half: bottomHalf + corner + flank + sh * Math.PI / 2

    /** Punto del contorno a distancia `s` del centro (negativa hacia la izquierda), separado `out` hacia fuera. */
    function at(s, out) {
        const side = s < 0 ? -1 : 1;
        let d = Math.abs(s), x, y, nx, ny;
        if (d <= bottomHalf) {
            x = d; y = height; nx = 0; ny = 1;
        } else if ((d -= bottomHalf) <= corner) {
            const a = d / r;
            nx = Math.sin(a); ny = Math.cos(a);
            x = bottomHalf + r * nx; y = height - r + r * ny;
        } else if ((d -= corner) <= flank) {
            x = bottomHalf + r; y = height - r - d; nx = 1; ny = 0;
        } else {
            const b = Math.min(Math.PI / 2, (d - flank) / sh);
            nx = Math.cos(b); ny = Math.sin(b);
            x = bottomHalf + r + sh - sh * nx; y = sh - sh * ny;
        }
        return Qt.point(width / 2 + side * (x + nx * out), y + ny * out);
    }

    /** Contorno ondulado: separación media `gap` y altura `swell` en píxeles; `seed` desfasa cada capa. */
    function wave(gap, swell, seed) {
        const u = style.unit, t = phase, z = style.waveSize, amp = swell * (1 + energy * 0.9);
        const n = Math.max(4, Math.ceil(half / Math.max(4, 7 * u)));
        const pts = [];
        for (let i = -n; i <= n; i++) {
            const s = half * i / n, q = s / u;
            // Tres ondas de distinto largo que viajan en sentidos opuestos: nunca se repite igual.
            const w = 0.5 * Math.sin(q * 0.034 - t * 1.15 + seed) + 0.32 * Math.sin(q * 0.057 + t * 0.85 + seed * 2.3)
                    + 0.18 * Math.sin(q * 0.091 - t * 1.7 + seed * 0.7);
            const fade = Math.min(1, (half - Math.abs(s)) / (30 * u));
            pts.push(at(s, Math.max(0, gap + amp * w) * z * u * fade * fade * (3 - 2 * fade)));
        }
        let path = "M" + pts[0].x.toFixed(2) + "," + pts[0].y.toFixed(2);
        for (let i = 1; i < pts.length - 1; i++)
            path += " Q" + pts[i].x.toFixed(2) + "," + pts[i].y.toFixed(2) + " "
                    + ((pts[i].x + pts[i + 1].x) / 2).toFixed(2) + "," + ((pts[i].y + pts[i + 1].y) / 2).toFixed(2);
        const last = pts[pts.length - 1];
        return path + " L" + last.x.toFixed(2) + "," + last.y.toFixed(2);
    }
    function faded(alpha) {
        return Qt.rgba(tint.r, tint.g, tint.b, tint.a * Math.min(1, alpha * style.waveOpacity));
    }

    visible: style.waves
    preferredRendererType: Shape.CurveRenderer

    ShapePath {
        fillColor: root.faded(0.10 + 0.05 * root.energy)
        strokeColor: "transparent"
        strokeWidth: 0
        PathSvg {
            path: root.wave(11, 8, 0)
        }
    }
    ShapePath {
        fillColor: root.faded(0.20 + 0.08 * root.energy)
        strokeColor: "transparent"
        strokeWidth: 0
        PathSvg {
            path: root.wave(6.5, 5.5, 2.1)
        }
    }
    ShapePath {
        fillColor: root.style.notch
        strokeColor: root.faded(0.45 + 0.3 * root.energy)
        strokeWidth: Math.max(1, root.style.unit)
        PathSvg {
            path: root.wave(3, 2.6, 4.2)
        }
    }
}
