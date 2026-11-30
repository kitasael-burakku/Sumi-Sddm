pragma ComponentBehavior: Bound
import QtQuick
import QtTest
import QtQuick.VirtualKeyboard
import "../../theme/sumi/components"
import "../../tools/harness"

/*
 * El teclado virtual REAL de Qt dentro del Greeter (fase D.1). Necesita su contexto de entrada, como el greeter X11
 * con InputMethod=qtvirtualkeyboard; por eso va aparte de tests/qml (sin él, el teclado no escribe y el Greeter no lo
 * ofrece: eso se prueba allí). Ejecutar con:
 *   QT_IM_MODULE=qtvirtualkeyboard QT_QPA_PLATFORM=offscreen qmltestrunner -input tests/qml-vk
 *
 * Las pulsaciones se simulan con el motor del teclado (`InputEngine.virtualKeyClick`), que es lo que hace cada tecla
 * del panel al soltarla; el clic real sobre las teclas se comprobó en la VM.
 */
TestCase {
    id: tc
    name: "VirtualKeyboard"
    when: windowShown
    visible: true
    width: 1280
    height: 800

    Component {
        id: backendC
        MockBackend {}
    }
    Component {
        id: usersC
        MockUsers {}
    }
    Component {
        id: sessionsC
        MockSessions {}
    }
    Component {
        id: greeterC
        Greeter {
            width: tc.width
            height: tc.height
        }
    }

    property var be
    property var g

    function find(item, name) {
        if (!item)
            return null;
        if (item.objectName === name)
            return item;
        const kids = item.children || [];
        for (let i = 0; i < kids.length; i++) {
            const r = find(kids[i], name);
            if (r)
                return r;
        }
        return null;
    }
    function pw() {
        return find(g, "passwordField");
    }
    function panel() {
        return find(g, "keyboardDock").panel;
    }
    function make(cfg) {
        be = createTemporaryObject(backendC, tc);
        const us = createTemporaryObject(usersC, tc, { lastUser: "bruno" });
        us.fill(3);
        const ss = createTemporaryObject(sessionsC, tc, { lastIndex: 1 });
        ss.fill(["Hyprland", "Hyprland (uwsm-managed)", "Plasma"]);
        g = createTemporaryObject(greeterC, tc, {
            users: us, sessions: ss, backend: be,
            cfg: Object.assign({ "animations": "false" }, cfg || {})
        });
        tryCompare(g, "ready", true);
        g.forceActiveFocus();
        g.expand();
        tryVerify(() => pw().input.activeFocus);
    }
    /** Una tecla del panel: el carácter va al objeto con el foco a través del contexto de entrada. */
    function vkey(ch) {
        tryVerify(() => InputContext.inputEngine.inputMethod !== null, 2000, "Qt terminó de cargar la disposición");
        verify(InputContext.inputEngine.virtualKeyClick(ch.toUpperCase().charCodeAt(0), ch, Qt.NoModifier));
    }
    function vtype(text) {
        for (let i = 0; i < text.length; i++)
            vkey(text.charAt(i));
    }

    function test_available_only_with_its_input_method() {
        make();
        verify(g.keyboardComponent !== null, "módulo QtQuick.VirtualKeyboard cargado");
        tryVerify(() => g.keyboardAvailable, 2000, "QT_IM_MODULE=qtvirtualkeyboard: el contexto de entrada es el suyo");
        verify(find(g, "keyboardButton").visible);
    }

    function test_focus_does_not_show_it() {
        make();
        tryVerify(() => g.keyboardAvailable);
        mouseClick(pw().input);  // un clic en el campo pide el teclado a Qt (InputMethod.show)
        wait(100);
        verify(!g.keyboardShown);
        verify(!panel().visible, "el panel sigue oculto");
        verify(!panel().active);
    }

    function test_type_and_log_in_with_the_virtual_keyboard() {
        make();
        tryVerify(() => g.keyboardAvailable);
        g.toggleKeyboard();
        verify(g.keyboardShown);
        tryVerify(() => InputMethod.visible && panel().active, 2000);
        verify(panel().visible);
        // Los campos de contraseña le dicen al teclado que el dato es sensible y sin predicción.
        verify(InputContext.inputMethodHints & Qt.ImhSensitiveData);
        verify(InputContext.inputMethodHints & Qt.ImhNoPredictiveText);
        vtype("s3cret");
        compare(pw().text.length, 6, "lo escrito en el teclado virtual llega al campo");
        verify(InputContext.preeditText === "", "sin texto provisional que se pueda leer");
        // La tecla Intro del panel envía el formulario, una sola vez.
        verify(InputContext.inputEngine.virtualKeyClick(Qt.Key_Return, "\n", Qt.NoModifier));
        compare(be.loginCount, 1);
        compare(be.lastUser, "bruno");
        compare(be.lastPasswordLength, 6);
        compare(be.lastSession, 1);
        compare(g.authState, "authenticating");
        wait(200);
        verify(g.keyboardShown, "esperar a SDDM no cierra el teclado (el campo pasa a sólo lectura)");
        ignoreWarning(/no focus to send key click/);  // Qt no envía teclas a un campo de sólo lectura
        vtype("x");  // el campo es de sólo lectura mientras se espera
        compare(pw().text.length, 6, "el campo es de sólo lectura mientras se espera a SDDM");
    }

    function test_virtual_keyboard_retry_after_failure() {
        make();
        tryVerify(() => g.keyboardAvailable);
        g.toggleKeyboard();
        vtype("bad");
        verify(InputContext.inputEngine.virtualKeyClick(Qt.Key_Return, "\n", Qt.NoModifier));
        be.loginFailed();
        compare(g.authState, "failed");
        compare(pw().text, "");
        wait(200);
        verify(g.keyboardShown, "sigue abierto para el reintento");
        tryVerify(() => pw().input.activeFocus);
        tryVerify(() => InputMethod.visible && panel().active, 2000, "y vuelve a escribir");
        vtype("good");
        compare(pw().text.length, 4);
        verify(InputContext.inputEngine.virtualKeyClick(Qt.Key_Return, "\n", Qt.NoModifier));
        compare(be.loginCount, 2);
        be.loginSucceeded();
        compare(g.authState, "succeeded");
        compare(pw().text, "");
    }

    function test_timeout_keeps_it_and_it_types_again() {
        make({ "authTimeout": "5" });
        tryVerify(() => g.keyboardAvailable);
        g.toggleKeyboard();
        tryVerify(() => panel().active);
        vtype("slow");
        verify(InputContext.inputEngine.virtualKeyClick(Qt.Key_Return, "\n", Qt.NoModifier));
        compare(g.authState, "authenticating");
        tryCompare(g, "authState", "idle", 7000);  // SDDM no contestó: el formulario vuelve a responder
        verify(g.attemptPending);
        verify(g.keyboardShown);
        tryVerify(() => InputMethod.visible && panel().active, 2000);
        vtype("again");
        verify(InputContext.inputEngine.virtualKeyClick(Qt.Key_Return, "\n", Qt.NoModifier));
        compare(be.loginCount, 1, "no se reenvía mientras el intento sigue abierto en SDDM");
        compare(g.message, "Still waiting for the login service to answer the previous attempt");
        be.loginFailed();  // respuesta tardía: se respeta
        compare(g.authState, "failed");
        verify(g.keyboardShown);
    }

    function test_hide_key_closes_it() {
        make();
        tryVerify(() => g.keyboardAvailable);
        g.toggleKeyboard();
        tryVerify(() => panel().active);
        InputMethod.hide();  // lo que hace la tecla de ocultar del panel
        tryVerify(() => !g.keyboardRequested, 2000, "el usuario lo cerró desde el propio teclado");
        verify(!g.keyboardShown);
        tryVerify(() => !panel().visible);
        verify(pw().input.activeFocus);
        mouseClick(pw().input);
        wait(100);
        verify(!g.keyboardShown, "y no vuelve solo al pulsar el campo");
    }

    function test_repeated_open_close_with_the_real_panel() {
        make();
        tryVerify(() => g.keyboardAvailable);
        for (let i = 0; i < 30; i++) {
            g.toggleKeyboard();
            if (i % 2 === 0)
                tryVerify(() => panel().active && panel().visible, 2000);
            else
                tryVerify(() => !panel().visible && !InputMethod.visible, 2000);
            verify(pw().input.activeFocus);
        }
        verify(!g.keyboardShown);
        g.toggleKeyboard();
        tryVerify(() => panel().active);
        vtype("ok");
        compare(pw().text.length, 2);
    }

    function test_sessions_page_and_back() {
        make();
        tryVerify(() => g.keyboardAvailable);
        g.toggleKeyboard();
        tryVerify(() => panel().active);
        g.openSessions();
        tryVerify(() => !panel().visible);
        verify(g.keyboardRequested, "apartarlo no es cerrarlo");
        g.chooseSession(2);
        tryVerify(() => panel().active && panel().visible, 2000);
        vtype("pw");
        compare(pw().text.length, 2);
        compare(g.sessionIndex, 2);
    }

    function test_panel_size_follows_the_screen() {
        make();
        for (const sz of [[640, 480], [1280, 800], [1920, 1080], [3840, 2160], [1080, 1920]]) {
            g.width = sz[0];
            g.height = sz[1];
            tryVerify(() => g.keyboardAvailable);
            g.toggleKeyboard();
            tryVerify(() => panel().active);
            const l = find(g, "keyboardDock");
            tryCompare(l, "y", g.height - l.height);
            verify(l.height >= 140, sz + ": alto " + l.height);
            verify(l.height <= g.height * 0.4 + 1, sz + ": alto " + l.height);
            verify(l.width <= g.width + 0.5);
            verify(l.y >= g.formBottom - 0.5, sz + ": no pisa Login Edge");
            g.toggleKeyboard();
        }
    }
}
