#version 440

// El cuerpo líquido de la ventana (LiquidSurface.qml): cuatro bordes (cabecera, barra lateral, pie y vista previa)
// unidos con un mínimo suave, de modo que donde se encuentran se funden en vez de hacer esquina. El borde de arriba,
// y menos el de abajo, ondulan con la música.
//
// Tras cambiarlo:  /usr/lib/qt6/bin/qsb --glsl "100 es,120,150" -o liquid.frag.qsb liquid.frag

layout(location = 0) in vec2 qt_TexCoord0;
layout(location = 0) out vec4 fragColor;

layout(std140, binding = 0) uniform buf {
    mat4 qt_Matrix;
    float qt_Opacity;
    float smoothing;   // alcance de la unión, en píxeles
    float depth;       // altura de la onda con el nivel al máximo
    float stroke;      // grosor del contorno, en píxeles de pantalla
    vec2 size;
    vec4 edges;        // arriba, izquierda, abajo, derecha
    vec4 swells;       // abombamiento de cada borde mientras se mueve
    vec4 body;
    vec4 rim;
    vec4 glow;
    mat4 bandsA;       // 32 niveles, 0..1
    mat4 bandsB;
};

float band(int i) {
    i = clamp(i, 0, 31);
    return i < 16 ? bandsA[i / 4][i % 4] : bandsB[(i - 16) / 4][i % 4];
}

// B-spline cúbica sobre los 32 niveles: sin picos aunque salten las bandas.
float level(float t) {
    float p = clamp(t, 0.0, 1.0) * 31.0;
    int i = int(floor(p));
    float f = p - float(i), g = 1.0 - f;
    return (g * g * g * band(i - 1)
            + (4.0 - 6.0 * f * f + 3.0 * f * f * f) * band(i)
            + (4.0 - 6.0 * g * g + 3.0 * g * g * g) * band(i + 1)
            + f * f * f * band(i + 2)) / 6.0;
}

float join(float a, float b) {
    float h = max(smoothing - abs(a - b), 0.0) / smoothing;
    return min(a, b) - h * h * smoothing * 0.25;
}

void main() {
    vec2 p = qt_TexCoord0 * size;
    float u = clamp((p.x - edges.y) / max(edges.w - edges.y, 1.0), 0.0, 1.0);
    float v = clamp((p.y - edges.x) / max(edges.z - edges.x, 1.0), 0.0, 1.0);
    float arcU = sin(u * 3.14159265), arcV = sin(v * 3.14159265);
    // la onda muere en los lados, donde el borde se une a los otros
    float wave = level(u) * smoothstep(0.0, 0.14, u) * smoothstep(0.0, 0.14, 1.0 - u);

    float top = p.y - (edges.x + depth * wave + swells.x * arcU);
    float left = p.x - (edges.y + swells.y * arcV);
    float bottom = (edges.z - 0.4 * depth * wave - swells.z * arcU) - p.y;
    float right = (edges.w - swells.w * arcV) - p.x;
    float field = join(join(top, left), join(bottom, right));     // < 0 dentro del líquido

    float dist = field / max(length(vec2(dFdx(field), dFdy(field))), 1e-4);
    float cover = clamp(0.5 - dist, 0.0, 1.0);
    float line = cover * clamp(stroke + 0.5 + dist, 0.0, 1.0);
    // la música ilumina el contorno y, apenas, la tinta que hay justo debajo
    float lit = clamp(wave * 1.5, 0.0, 1.0);
    float under = lit * 0.16 * exp(min(field, 0.0) / 12.0);

    vec4 colour = mix(body, glow, under);
    colour = mix(colour, mix(rim, glow, lit), line);
    fragColor = colour * cover * qt_Opacity;
}
