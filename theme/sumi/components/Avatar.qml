import QtQuick
import QtQuick.Effects

/*
 * Avatar circular. Muestra iniciales si no hay imagen, si la imagen es la genérica de SDDM
 * (`…/faces/.face.icon`) o si falla al cargar.
 *
 * Sólo se cargan imágenes de directorios de root (`trustedDirs`: AccountsService y /usr/share, donde está FacesDir).
 * SDDM puede dar `~/.face.icon`, que controla cada usuario: un FIFO ahí bloquea el único hilo de carga de imágenes
 * del greeter y ni el wallpaper ni los demás avatares llegan a cargarse (fase D, confirmado en una VM). En su lugar
 * se prueba el icono de AccountsService del usuario (lo que escriben `sumi-sddm avatar set` y Sumi Settings) y, si
 * no hay, las iniciales. Con RHI, la máscara es un MultiEffect; con el
 * renderizador software (sin MultiEffect) un Canvas dibuja la imagen dentro de un círculo
 * (`clip` de un Rectangle sólo recorta al rectángulo: el radio no cuenta).
 */
Item {
    id: root

    required property Style style
    property string source: ""
    /** Nombre de usuario (login): para buscar su icono de AccountsService si `source` no es de confianza. */
    property string userName: ""
    /** Nombre visible, para las iniciales y el color de reserva. */
    property string label: ""
    /**
     * SDDM da a todos el icono genérico cuando hay más de 7 usuarios (DisableAvatarsThreshold), y cuentan también los
     * de sistema, como los 32 de Nix. Entonces se prueba el icono de AccountsService en vez de darlo por bueno.
     */
    property bool genericUnreliable: false
    /** Directorios de root de los que se cargan imágenes (las pruebas añaden el de sus fixtures). */
    property var trustedDirs: ["/var/lib/AccountsService/icons/", "/usr/share/"]

    /**
     * Ruta absoluta, ya normalizada y dentro de un directorio de confianza. Sólo caracteres corrientes: la imagen se
     * carga como `file://` + ruta y Qt DECODIFICA los escapes al abrirla (comprobado en Qt 6.12: `/usr/share/%2e%2e/…`
     * abre un archivo fuera de /usr/share), así que `%` no puede pasar; `?` y `#` cortarían la URL. Tampoco segmentos
     * `.`, `..` ni vacíos (fase D.1).
     */
    function trusted(path) {
        if (!/^\/[A-Za-z0-9 _.,@+=:~-]+(\/[A-Za-z0-9 _.,@+=:~-]+)*$/.test(path))
            return false;
        if (path.split("/").some(seg => seg === "." || seg === ".."))
            return false;
        return trustedDirs.some(dir => path.startsWith(dir));
    }
    /** Ruta local de la imagen que se cargará ("" = iniciales). */
    readonly property string imagePath: {
        const p = source.startsWith("file://") ? source.slice(7) : source;
        if (p !== "" && trusted(p) && !(genericUnreliable && isGeneric(p)))
            return p;
        if (/^[a-z_][a-z0-9_.-]{0,31}$/.test(userName))
            return trustedDirs[0] + userName;     // el icono de AccountsService, de root
        return "";
    }
    property real size: 64

    implicitWidth: size
    implicitHeight: size

    function isGeneric(path) {
        return /\/faces\/\.face\.icon$/.test(path);
    }
    readonly property bool genericFace: imagePath === "" || isGeneric(imagePath)
    readonly property bool showingImage: !genericFace && img.status === Image.Ready

    readonly property string initials: {
        const parts = label.trim().split(/\s+/).filter(p => p.length > 0);
        if (parts.length === 0)
            return "?";
        const first = parts[0].charAt(0);
        const second = parts.length > 1 ? parts[parts.length - 1].charAt(0) : "";
        return String(first + second).toUpperCase();
    }
    /** Tono estable por nombre, apagado para no competir con el acento. */
    readonly property color fallbackColor: {
        let h = 0;
        for (let i = 0; i < label.length; i++)
            h = (h * 31 + label.charCodeAt(i)) % 360;
        return Qt.hsla(h / 360, 0.22, 0.34, 1);
    }

    Rectangle {
        anchors.fill: parent
        radius: width / 2
        visible: !root.showingImage
        gradient: Gradient {
            GradientStop {
                position: 0
                color: Qt.lighter(root.fallbackColor, 1.25)
            }
            GradientStop {
                position: 1
                color: root.fallbackColor
            }
        }
        Text {
            anchors.centerIn: parent
            text: root.initials
            color: "white"
            opacity: 0.92
            font.family: root.style.fontFamily
            font.pixelSize: root.size * 0.36
            font.weight: Font.DemiBold
        }
    }

    Image {
        id: img
        anchors.fill: parent
        source: root.genericFace ? "" : "file://" + root.imagePath
        sourceSize.width: Math.ceil(root.size * 2)
        sourceSize.height: Math.ceil(root.size * 2)
        fillMode: Image.PreserveAspectCrop
        asynchronous: true
        smooth: true
        visible: false
        // La capa no depende del estado de carga: al cambiar de tamaño en caliente la imagen se vuelve a decodificar
        // (Loading → Ready) y, si la capa se apagaba y encendía, el MultiEffect se quedaba sin contenido (fase D, D4).
        layer.enabled: !root.genericFace && !root.style.softwareRenderer
    }

    Rectangle {
        id: mask
        anchors.fill: parent
        radius: width / 2
        visible: false
        layer.enabled: true
        layer.smooth: true
    }

    MultiEffect {
        anchors.fill: parent
        visible: root.showingImage && !root.style.softwareRenderer
        source: img
        maskEnabled: true
        maskSource: mask
        maskThresholdMin: 0.5
        maskSpreadAtMin: 1.0
    }

    // Reserva sin efectos: la imagen ya cargada, recortada como «cover» y dibujada dentro de un círculo.
    Canvas {
        id: soft
        objectName: "avatarCanvas"
        anchors.fill: parent
        visible: root.showingImage && root.style.softwareRenderer
        readonly property bool wanted: root.showingImage && root.style.softwareRenderer
        // El Canvas carga su propia copia: dibujar desde el Image oculto no funciona con el renderizador software.
        readonly property url src: wanted ? img.source : ""
        onSrcChanged: if (src.toString() !== "") loadImage(src)
        onImageLoaded: requestPaint()
        // Sólo hace falta la proporción («cover»); createImageData(url) no da el tamaño en Qt 6.12.
        Image {
            id: ratio
            visible: false
            source: soft.src
            sourceSize.width: 64
            asynchronous: true
            onStatusChanged: soft.requestPaint()
        }
        onWantedChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const ctx = getContext("2d");
            ctx.reset();
            if (!wanted || !isImageLoaded(src) || ratio.status !== Image.Ready || ratio.implicitHeight <= 0)
                return;
            const aspect = ratio.implicitWidth / ratio.implicitHeight;
            const dw = Math.max(width, height * aspect), dh = Math.max(height, width / aspect);
            ctx.save();
            ctx.beginPath();
            ctx.arc(width / 2, height / 2, Math.min(width, height) / 2, 0, 2 * Math.PI);
            ctx.closePath();
            ctx.clip();
            ctx.drawImage(src, (width - dw) / 2, (height - dh) / 2, dw, dh);
            ctx.restore();
        }
    }
}
