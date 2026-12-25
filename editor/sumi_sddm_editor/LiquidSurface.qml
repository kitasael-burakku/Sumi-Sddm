import QtQuick

/**
 * The window's single liquid body: title bar, sidebar, footer and preview are not four panels but the edges of one
 * shape, welded with a smooth minimum (liquid.frag) so they melt into each other and into the window's sides. While
 * music plays, the upper edge ripples with it (and the lower one, less); in silence nothing is redrawn.
 *
 * Without shaders (Qt's software renderer) the same four edges are plain rectangles, still.
 */
Item {
    id: root

    /** Inner edges of the body, in this item's coordinates: what is between them is the content. */
    property real topEdge: 0
    property real leftEdge: 0
    property real bottomEdge: height
    property real rightEdge: width
    /** How much each edge bulges ahead of itself while it moves (px, at its middle). */
    property vector4d swells: Qt.vector4d(0, 0, 0, 0)
    /** How far the music lifts the upper edge (px). */
    property real depth: Tones.waveDepth
    /** Levels of the music, 0..1, low to high; empty = silence. */
    property var levels: []

    readonly property bool fluid: GraphicsInfo.api !== GraphicsInfo.Software && effect.status !== ShaderEffect.Error

    // ---- the music, as springs ---------------------------------------------------------------------------------------
    // Each band is a spring pulled by its level: it overshoots and settles like a liquid instead of jumping between
    // readings. Mirrored, with the bass in the middle.
    readonly property int bands: 32
    property var heights: new Array(32).fill(0)
    property var speeds: new Array(32).fill(0)
    property bool restless: false
    onLevelsChanged: if (levels.length > 0 && levels.some(level => level > 0.002)) restless = true

    function flow(dt) {
        const next = heights.slice();
        const count = levels.length;
        let moving = false;
        for (let i = 0; i < bands; ++i) {
            const fromMiddle = i < bands / 2 ? bands / 2 - 1 - i : i - bands / 2;
            const target = count > 0 ? Math.min(1, levels[Math.min(count - 1, Math.floor(fromMiddle * count * 2 / bands))]) : 0;
            speeds[i] += ((target - next[i]) * 170 - speeds[i] * 13) * dt;
            next[i] += speeds[i] * dt;
            if (target > 0.002 || Math.abs(next[i]) > 0.002 || Math.abs(speeds[i]) > 0.02) moving = true;
        }
        if (!moving) {
            next.fill(0);
            speeds.fill(0);
        }
        heights = next;
        restless = moving;
    }
    FrameAnimation {
        property real pending: 0
        running: root.restless && root.fluid && root.visible
        onTriggered: {
            // 60 veces por segundo bastan, también en un monitor de 200 Hz.
            pending += Math.min(frameTime, 0.05);
            if (pending < 1 / 63) return;
            const steps = Math.ceil(pending / 0.017);
            for (let i = 0; i < steps; ++i) root.flow(pending / steps);
            pending = 0;
        }
    }
    function matrix(offset) {
        // Qt.matrix4x4 va por filas y el shader lee por columnas
        const h = i => heights[offset + i];
        return Qt.matrix4x4(h(0), h(4), h(8), h(12), h(1), h(5), h(9), h(13),
                            h(2), h(6), h(10), h(14), h(3), h(7), h(11), h(15));
    }

    ShaderEffect {
        id: effect
        anchors.fill: parent
        visible: root.fluid
        blending: true
        readonly property real smoothing: Tones.liquidSmoothing
        readonly property real depth: root.depth
        readonly property real stroke: Tones.stroke * Screen.devicePixelRatio
        readonly property size size: Qt.size(width, height)
        readonly property vector4d edges: Qt.vector4d(root.topEdge, root.leftEdge, root.bottomEdge, root.rightEdge)
        readonly property vector4d swells: root.swells
        readonly property color body: Tones.liquid
        readonly property color rim: Tones.liquidRim
        readonly property color glow: Tones.accent
        readonly property matrix4x4 bandsA: root.matrix(0)
        readonly property matrix4x4 bandsB: root.matrix(16)
        fragmentShader: "liquid.frag.qsb"
    }

    // ---- sin shaders -------------------------------------------------------------------------------------------------
    component Slab: Rectangle {
        visible: !root.fluid && width > 0 && height > 0
        color: Tones.liquid
    }
    Slab { width: root.width; height: root.topEdge }
    Slab { width: root.leftEdge; height: root.height }
    Slab { y: root.bottomEdge; width: root.width; height: root.height - y }
    Slab { x: root.rightEdge; width: root.width - x; height: root.height }
}
