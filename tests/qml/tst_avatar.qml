pragma ComponentBehavior: Bound
import QtQuick
import QtTest
import "../../theme/sumi/components"

/*
 * El avatar con imagen es un CÍRCULO con los dos renderizadores: MultiEffect con RHI y un Canvas con el software
 * (antes, `clip` de un Rectangle dejaba un cuadrado que tapaba el anillo). Fixture: 300×200, verde con un disco
 * claro en el centro; «cover» recorta los lados. Detrás, un fondo rojo: en la esquina debe verse rojo.
 */
TestCase {
    id: tc
    name: "Avatar"
    when: windowShown
    visible: true
    width: 200
    height: 200

    Component {
        id: avatarC
        Item {
            id: box
            width: 120
            height: 120
            property alias avatar: av
            // fondo rojo: donde el avatar no pinta (fuera del círculo) se ve rojo
            Rectangle {
                anchors.fill: parent
                color: "#ff0000"
            }
            Style {
                id: st
                source: ({})
                softwareRenderer: box.GraphicsInfo.api === GraphicsInfo.Software
            }
            Avatar {
                id: av
                anchors.fill: parent
                style: st
                label: "Test User"
                trustedDirs: [Qt.resolvedUrl("../fixtures/").toString().replace("file://", "")]
                source: Qt.resolvedUrl("../fixtures/avatar-wide.png").toString().replace("file://", "")
            }
        }
    }

    function test_round_image_on_this_renderer() {
        const box = createTemporaryObject(avatarC, tc);
        tryVerify(() => box.avatar.showingImage, 5000, "la imagen carga");
        wait(400);    // el Canvas (software) carga su propia copia
        const img = grabImage(box);
        const center = img.pixel(60, 60), corner = img.pixel(4, 4), side = img.pixel(4, 60);
        verify(center.a > 0.95 && center.r > 0.9, "centro: el disco claro (" + center + ")");
        verify(side.g > 0.5 && side.r < 0.35, "borde izquierdo a media altura: verde de la imagen (" + side + ")");
        verify(corner.r > 0.9 && corner.g < 0.15, "esquina: se ve el fondo rojo, recortado en círculo (" + corner + ")");
    }

    // Con más de 7 usuarios SDDM da a todos el icono genérico: entonces se busca el de AccountsService.
    function test_generic_icon_with_many_users() {
        const box = createTemporaryObject(avatarC, tc);
        const av = box.avatar;
        const dir = av.trustedDirs[0];
        av.userName = "avatar-wide.png";     // hace de icono de AccountsService: trustedDirs[0] + usuario
        av.trustedDirs = [dir, "/usr/share/"];
        av.source = "/usr/share/sddm/faces/.face.icon";
        verify(av.genericFace, "con pocos usuarios, el genérico significa que no tiene avatar");
        av.genericUnreliable = true;
        compare(av.imagePath, dir + "avatar-wide.png");
        tryVerify(() => av.showingImage, 5000);
    }

    // Fase D (D4): al cambiar de tamaño en caliente (cambio de resolución), el avatar se vuelve a decodificar con otro
    // sourceSize; tiene que seguir viéndose (en una VM con X11 quedaba un anillo vacío).
    function test_round_image_survives_a_size_change() {
        const box = createTemporaryObject(avatarC, tc);
        tryVerify(() => box.avatar.showingImage, 5000, "la imagen carga");
        for (const s of [86, 120, 43, 120]) {
            box.avatar.size = s;
            box.width = s;
            box.height = s;
            wait(50);
            tryVerify(() => box.avatar.showingImage, 5000, "vuelve a cargar a " + s);
            wait(400);
            const img = grabImage(box);
            const c = img.pixel(Math.floor(s / 2), Math.floor(s / 2));
            verify(c.a > 0.95 && c.r > 0.9 && c.g > 0.9, "a " + s + " px el centro es el disco claro de la imagen (" + c + ")");
        }
    }

    // Fase D: sólo directorios de root; ~/.face.icon (lo controla cada usuario) se sustituye por su icono de AccountsService.
    function test_only_root_directories_are_loaded() {
        const a = createTemporaryObject(avatarC, tc).avatar;
        a.trustedDirs = ["/var/lib/AccountsService/icons/", "/usr/share/"];   // los de producción
        a.source = "/var/lib/AccountsService/icons/alice";
        compare(a.imagePath, "/var/lib/AccountsService/icons/alice");
        a.source = "file:///usr/share/sddm/faces/bob.face.icon";
        compare(a.imagePath, "/usr/share/sddm/faces/bob.face.icon");
        a.userName = "carol";
        a.source = "/home/carol/.face.icon";
        compare(a.imagePath, "/var/lib/AccountsService/icons/carol", "~/.face.icon: el de AccountsService");
        // Fase D.1: escapes que Qt decodifica al abrir el archivo, segmentos al final, URL con consulta o fragmento,
        // otros esquemas, separadores raros y caracteres de control.
        for (const bad of ["/usr/share/../home/x/.face.icon", "/usr/share/./x", "/var/lib/AccountsService/icons//x",
                           "/tmp/face.png", "relative.png", "/usr/share/%2e%2e/home/x/.face.icon",
                           "/usr/share/%2E%2E/%2E%2E/tmp/x.png", "/usr/share/..%2fhome/x", "/usr/share/x%00.png",
                           "/usr/share/..", "/usr/share/.", "/usr/share/sddm/faces/", "/usr/share/x?y=1", "/usr/share/x#a",
                           "/usr/share\\..\\home", "/usr/share/x\n.png", "file://localhost/usr/share/x",
                           "file:/usr/share/x", "FILE:///usr/share/x", "image://avatar/x", "http://h/usr/share/x",
                           "/usr/share/\u2215home", "/var/lib/AccountsService/icons/../../../../home/x"]) {
            a.source = bad;
            compare(a.imagePath, "/var/lib/AccountsService/icons/carol", bad);
        }
        a.userName = "../etc/shadow";
        a.source = "/home/x/.face.icon";
        compare(a.imagePath, "", "un nombre raro no forma rutas");
        verify(a.genericFace);
        a.userName = "";
        a.source = "/usr/share/sddm/faces/.face.icon";
        verify(a.genericFace, "la genérica de SDDM: iniciales");
        a.source = "file:///usr/share/sddm/faces/ana.face.icon";
        compare(a.imagePath, "/usr/share/sddm/faces/ana.face.icon", "lo que SDDM ofrece de FacesDir sigue valiendo");
        a.source = "/usr/share/sddm/themes/sumi/faces/.face.icon";
        verify(a.genericFace);
    }

    function test_initials_without_image() {
        const box = createTemporaryObject(avatarC, tc);
        box.avatar.source = "";
        verify(!box.avatar.showingImage);
        compare(box.avatar.initials, "TU");
    }
}
