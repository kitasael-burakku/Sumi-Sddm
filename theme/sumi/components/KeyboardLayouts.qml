import QtQuick

/*
 * Distribuciones de teclado, sólo para enseñarlas: con más de una, una contraseña puede fallar por la distribución.
 *
 * En X11 las da SDDM, con la activa. En Wayland SDDM no las conoce: se leen del archivo de X11 que escribe localectl
 * (el mismo del que ryoku-greeter toma las de weston) y no se puede saber cuál está activa. Qt sólo deja leerlo si
 * GreeterEnvironment tiene QML_XHR_ALLOW_FILE_READ=1, como en Ryoku; si no, no se enseña nada.
 */
QtObject {
    id: root

    /** `keyboard` de SDDM: layouts (con shortName) y currentLayout. */
    property var keyboard: null
    property bool wayland: false
    property url file: "file:///etc/X11/xorg.conf.d/00-keyboard.conf"

    property var fileCodes: []
    property string fileChord: ""

    readonly property var codes: {
        if (wayland)
            return fileCodes;
        const list = keyboard && keyboard.layouts ? keyboard.layouts : [];
        const out = [];
        for (let i = 0; i < list.length; i++)
            out.push(clean(list[i].shortName));
        return out;
    }
    /** Índice de la distribución activa, o −1 si no se sabe. */
    readonly property int current: !wayland && keyboard && keyboard.currentLayout !== undefined ? keyboard.currentLayout : -1
    /** Teclas que la cambian, o "" si no se sabe. */
    readonly property string chord: wayland ? fileChord : ""
    readonly property bool several: codes.length > 1

    readonly property var chords: ({
            "alt_shift_toggle": "Alt+Shift", "ctrl_shift_toggle": "Ctrl+Shift", "ctrl_alt_toggle": "Ctrl+Alt",
            "win_space_toggle": "Super+Space", "ctrl_space_toggle": "Ctrl+Space", "alt_space_toggle": "Alt+Space",
            "caps_toggle": "Caps Lock", "shift_caps_toggle": "Shift+Caps Lock", "alt_caps_toggle": "Alt+Caps Lock",
            "menu_toggle": "Menu"
        })

    function clean(code) {
        return String(code || "").replace(/[^A-Za-z0-9_-]/g, "").slice(0, 8).toUpperCase();
    }
    function parse(text) {
        const option = name => {
            const m = new RegExp('^\\s*Option\\s+"' + name + '"\\s+"([^"]*)"', "im").exec(text);
            return m ? m[1].split(",").map(s => s.trim()) : [];
        };
        fileCodes = option("XkbLayout").map(clean).filter(c => c !== "").slice(0, 4);
        const group = option("XkbOptions").filter(o => o.startsWith("grp:"));
        // Sin tecla configurada, ryoku-greeter añade Alt+Mayús.
        fileChord = group.length === 0 ? "Alt+Shift" : chords[group[0].slice(4)] || "";
    }

    Component.onCompleted: {
        if (!wayland)
            return;
        const req = new XMLHttpRequest();
        req.onreadystatechange = () => {
            if (req.readyState === XMLHttpRequest.DONE && req.responseText)
                root.parse(req.responseText);
        };
        try {
            req.open("GET", file);
            req.send();
        } catch (e) {
            // Sin permiso para leer archivos: no se enseñan.
        }
    }
}
