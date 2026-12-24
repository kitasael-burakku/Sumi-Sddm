pragma ComponentBehavior: Bound
import QtQuick
import QtTest
import "../../theme/sumi/components"
import "../../tools/harness"

/*
 * Comportamiento del Greeter con dobles de SDDM: teclado, foco, autenticación, errores, energía,
 * sesiones, usuarios y configuración inválida. Ejecutar con:
 *   QT_QPA_PLATFORM=offscreen qmltestrunner -input tests/qml
 */
TestCase {
    id: tc
    name: "Greeter"
    when: windowShown
    visible: true  // TestCase es invisible por defecto: sus hijos heredarían visible=false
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
        id: keyboardC
        MockKeyboard {}
    }
    Component {
        id: greeterC
        Greeter {
            width: tc.width
            height: tc.height
        }
    }

    property var be
    property var us
    property var ss
    property var kb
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
    function un() {
        return find(g, "usernameField");
    }

    /** Monta un Greeter nuevo. `cfg` se mezcla sobre {animations:false}. */
    function make(opts) {
        opts = opts || {};
        be = createTemporaryObject(backendC, tc);
        us = createTemporaryObject(usersC, tc, { lastUser: opts.lastUser !== undefined ? opts.lastUser : "bruno" });
        us.fill(opts.users !== undefined ? opts.users : 3, opts.icon);
        ss = createTemporaryObject(sessionsC, tc, { lastIndex: opts.lastSession !== undefined ? opts.lastSession : 1 });
        ss.fill(opts.sessions !== undefined ? opts.sessions : ["Hyprland", "Hyprland (uwsm-managed)", "Plasma"]);
        kb = createTemporaryObject(keyboardC, tc);
        for (const k in (opts.backend || {}))
            be[k] = opts.backend[k];
        const props = {
            users: us, sessions: ss, backend: be, keyboardState: kb,
            primary: opts.primary !== undefined ? opts.primary : true,
            cfg: Object.assign({ "animations": "false" }, opts.cfg || {})
        };
        if (opts.wayland !== undefined)
            props.wayland = opts.wayland;
        if (opts.screenCount !== undefined)
            props.screenCount = opts.screenCount;
        if (opts.keyboard !== undefined)
            props.keyboardSource = opts.keyboard;
        g = createTemporaryObject(greeterC, tc, props);
        verify(g !== null);
        // init() se ejecuta con Qt.callLater
        tryCompare(g, "ready", true);
        compare(g.userIndex, opts.expectUser !== undefined ? opts.expectUser : (opts.users === 0 ? -1 : 1));
        g.forceActiveFocus();
        return g;
    }
    /**
     * Clic tras resolver la disposición: con el bucle de render de OpenGL el Row puede no haberse
     * colocado aún (polish pendiente) y el mosaico seguiría en x=0, encima de otro. Una persona no
     * puede hacer clic antes del primer fotograma, así que esperar es lo realista.
     */
    function clickItem(item) {
        verify(item !== null);
        for (let p = item.parent; p; p = p.parent)
            tryVerify(() => !isPolishScheduled(p), 2000);
        mouseClick(item);
    }
    function typeText(t) {
        for (let i = 0; i < t.length; i++)
            keyClick(t.charAt(i));
    }

    // ── Estado inicial ──────────────────────────────────────────────────────────────────
    function test_initial_state() {
        make();
        compare(g.notchMode, "compact");
        compare(g.authState, "idle");
        compare(g.currentLogin, "bruno", "lastUser preselected");
        compare(g.sessionIndex, 1, "sessionModel.lastIndex preselected");
        compare(g.manualEntry, false);
        verify(!find(g, "suspendButton").visible, "suspend hidden by default");
        verify(find(g, "poweroffButton").visible === false, "power buttons live in the (hidden) expanded page");
    }

    function test_last_user_unknown_falls_back_to_index() {
        make({ lastUser: "nobody", expectUser: 0 });
        compare(g.userIndex, 0);
    }

    function test_start_expanded_option() {
        make({ cfg: { "notchStartExpanded": "true" } });
        tryCompare(g, "notchMode", "expanded");
        tryVerify(() => pw().input.activeFocus);
    }

    // ── Teclado y foco ──────────────────────────────────────────────────────────────────
    function test_typing_in_compact_expands_and_keeps_character() {
        make();
        keyClick("s");
        compare(g.notchMode, "expanded");
        compare(pw().text.length, 1, "first keystroke not lost");
        tryVerify(() => pw().input.activeFocus, 1000, "password field focused");
        typeText("ecret");
        compare(pw().text.length, 6);
    }

    function test_enter_in_compact_expands_without_login() {
        make();
        keyClick(Qt.Key_Return);
        compare(g.notchMode, "expanded");
        compare(be.loginCount, 0);
    }

    function test_escape_clears_then_collapses() {
        make();
        typeText("abc");
        keyClick(Qt.Key_Escape);
        compare(pw().text, "");
        compare(g.notchMode, "expanded");
        verify(!pw().input.canUndo, "undo history wiped");
        keyClick(Qt.Key_Escape);
        compare(g.notchMode, "compact");
    }

    function test_tab_reaches_session_and_power_controls() {
        make();
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        keyClick(Qt.Key_Tab);
        verify(find(g, "sessionButton").activeFocus, "Tab → session");
        keyClick(Qt.Key_Tab);
        verify(find(g, "rebootButton").activeFocus, "Tab → restart");
        keyClick(Qt.Key_Tab);
        verify(find(g, "poweroffButton").activeFocus, "Tab → shut down");
        keyClick(Qt.Key_Tab);
        verify(find(g, "userStrip").activeFocus, "Tab → user strip");
    }

    function test_tab_cycles_and_shift_tab_reverses() {
        make();
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        for (let i = 0; i < 5; i++)
            keyClick(Qt.Key_Tab);
        verify(pw().input.activeFocus, "tras los usuarios, Tab vuelve a la contraseña");
        keyClick(Qt.Key_Tab, Qt.ShiftModifier);
        verify(find(g, "userStrip").activeFocus, "Mayús+Tab → usuarios");
        keyClick(Qt.Key_Tab, Qt.ShiftModifier);
        verify(find(g, "poweroffButton").activeFocus, "Mayús+Tab → apagar");
    }

    // ── Accesibilidad (Fase 6): todo lo que toma foco con Tab tiene rol y nombre ────────
    function a11yProblems(state) {
        const bad = [];
        const walk = item => {
            if (!item || !item.visible)
                return;
            const focusable = item.activeFocusOnTab === true || item instanceof TextInput;
            if (focusable && item.enabled !== false) {
                const acc = item.Accessible;
                const name = acc ? String(acc.name || "") : "";
                // un campo de contraseña no puede tener nombre en Qt 6.12: vale su descripción o «labelled by»
                const labelled = acc && acc.passwordEdit && (String(acc.description || "") !== "" || !!acc.labelledBy);
                if (!acc || acc.role === 0 || (name.trim() === "" && !labelled)) {
                    let where = item.objectName || item.toString();
                    for (let q = item.parent; q && q !== g; q = q.parent)
                        if (q.objectName)
                            where = q.objectName + "/" + where;
                    bad.push(state + ":" + where + " role=" + (acc ? acc.role : "-") + " name=" + JSON.stringify(name));
                }
            }
            for (const c of item.children || [])
                walk(c);
        };
        walk(g);
        return bad;
    }
    function test_accessible_names_in_every_state() {
        let bad = [];
        make();
        bad = bad.concat(a11yProblems("compact"));
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        bad = bad.concat(a11yProblems("expanded"));
        g.openSessions();
        tryCompare(g, "notchMode", "sessions");
        bad = bad.concat(a11yProblems("sessions"));
        keyClick(Qt.Key_Escape);
        g.requestPower("reboot");
        tryCompare(g, "notchMode", "confirm");
        bad = bad.concat(a11yProblems("confirm"));
        make({ users: 0 });
        g.expand();
        bad = bad.concat(a11yProblems("manual"));
        compare(bad.join("\n"), "", "controles sin rol o sin nombre accesible");
    }

    // ── Autenticación ───────────────────────────────────────────────────────────────────
    function test_enter_submits_once_with_selected_session() {
        make();
        typeText("hunter22");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1);
        compare(be.lastUser, "bruno");
        compare(be.lastPasswordLength, 8);
        compare(be.lastSession, 1);
        compare(g.authState, "authenticating");
        verify(pw().readOnly, "field read-only while authenticating");
        keyClick(Qt.Key_Return);
        g.submit();
        compare(be.loginCount, 1, "no double submit");
        verify(!find(g, "poweroffButton").enabled, "power disabled while authenticating");
    }

    function test_empty_password_is_not_submitted() {
        make();
        g.expand();
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 0);
        compare(g.messageKind, "info");
        verify(g.message.length > 0);
    }

    function test_failed_login_wipes_password_and_shows_error() {
        make();
        typeText("wrong");
        keyClick(Qt.Key_Return);
        be.loginFailed();
        compare(g.authState, "failed");
        compare(pw().text, "");
        verify(!pw().input.canUndo, "previous password not recoverable with undo");
        compare(g.messageKind, "error");
        verify(find(g, "messageRow").visible);
        tryVerify(() => pw().input.activeFocus, 1000, "focus back on password");
        verify(!pw().readOnly);
        keyClick("x");
        compare(g.message, "", "typing clears the error");
        compare(g.authState, "idle");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 2, "can retry");
    }

    function test_succeeded_login_wipes_password() {
        make();
        typeText("right");
        keyClick(Qt.Key_Return);
        be.loginSucceeded();
        compare(g.authState, "succeeded");
        compare(pw().text, "");
        g.submit();
        compare(be.loginCount, 1);
    }

    function test_information_message_is_sanitized() {
        make();
        g.expand();
        be.informationMessage("Password expires\nsoon\u0007");
        compare(g.messageKind, "info");
        compare(g.message, "Password expires soon");
    }

    function test_auth_timeout_reenables_form() {
        make({ cfg: { "authTimeout": "5" } });
        typeText("pw");
        keyClick(Qt.Key_Return);
        compare(g.authState, "authenticating");
        tryCompare(g, "authState", "idle", 7000);
        // Fase D.1: el intento sigue abierto en SDDM; no se dice que terminó ni se invita a reintentar.
        compare(g.messageKind, "info");
        compare(g.message, "The login service hasn't answered yet. Your attempt is still pending.");
        verify(g.message.indexOf("Try again") < 0);
        verify(!pw().readOnly);
    }

    function test_backend_missing_is_reported() {
        make();
        g.backend = null;
        typeText("pw");
        keyClick(Qt.Key_Return);
        compare(g.authState, "idle");
        compare(g.messageKind, "error");
    }

    function test_no_sessions_blocks_login() {
        make({ sessions: [] });
        compare(g.sessionCount, 0);
        typeText("pw");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 0);
        compare(g.messageKind, "error");
        verify(!find(g, "sessionButton").enabled);
    }

    // ── Usuarios ────────────────────────────────────────────────────────────────────────
    function test_switching_user_wipes_password() {
        make();
        typeText("secret");
        g.selectUser(2, false);
        compare(g.currentLogin, "chen");
        compare(pw().text, "");
        verify(!pw().input.canUndo);
        tryVerify(() => pw().input.activeFocus);
    }

    function test_user_strip_keyboard() {
        make();
        const strip = find(g, "userStrip");
        strip.forceActiveFocus();
        keyClick(Qt.Key_Right);
        compare(g.userIndex, 2);
        verify(strip.activeFocus, "focus stays on the strip while browsing");
        keyClick(Qt.Key_Right);
        compare(g.userIndex, 0, "wraps (no 'Other' tile by default)");
        keyClick(Qt.Key_Left);
        compare(g.userIndex, 2);
        keyClick("p");
        tryVerify(() => pw().input.activeFocus);
        compare(pw().text.length, 1, "typing on the strip goes to the password");
    }

    function test_click_user_tile() {
        make();
        const tile = find(g, "userTile0");
        verify(tile !== null);
        clickItem(tile);
        compare(g.userIndex, 0);
        compare(g.notchMode, "expanded");
    }

    function test_user_without_password() {
        // MockUsers: el índice 4 («emeka») no necesita contraseña.
        make({ users: 5 });
        g.selectUser(4, false);
        compare(g.needsPassword, false);
        verify(!pw().visible);
        verify(find(g, "loginButton").visible);
        tryVerify(() => find(g, "loginButton").activeFocus);
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1);
        compare(be.lastPasswordLength, 0);
    }

    function test_manual_entry_when_no_users() {
        make({ users: 0 });
        compare(g.manualEntry, true);
        verify(!find(g, "userStrip").visible);
        keyClick("r");
        compare(g.notchMode, "expanded");
        compare(un().text, "r", "first character goes to the user name");
        tryVerify(() => un().input.activeFocus);
        typeText("oot");
        keyClick(Qt.Key_Return);
        tryVerify(() => pw().input.activeFocus, 1000, "Enter on user name → password");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 0, "empty password refused");
        typeText("pw");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1);
        compare(be.lastUser, "root");
        be.loginFailed();
        compare(un().text, "root", "user name kept after failure");
        compare(pw().text, "");
    }

    function test_manual_entry_requires_user_name() {
        make({ users: 0 });
        g.expand();
        g.submit();
        compare(be.loginCount, 0);
        compare(g.messageKind, "error");
    }

    function test_manual_never_cannot_lock_out() {
        make({ users: 0, cfg: { "manualUser": "never" } });
        compare(g.manualEntry, true, "no users → manual entry even with manualUser=never");
    }

    function test_other_tile_when_manual_always() {
        make({ cfg: { "manualUser": "always" } });
        const other = find(g, "userTileOther");
        verify(other.visible);
        clickItem(other);
        compare(g.manualEntry, true);
        compare(g.currentLogin, "");
    }

    function test_avatar_fallbacks() {
        // Una imagen de un directorio de confianza que no carga → iniciales; ningún error lanzado.
        ignoreWarning(new RegExp("Cannot open: file:///usr/share/sumi-test-missing/avatar.png"));
        make({ icon: "/usr/share/sumi-test-missing/avatar.png" });
        const tile = find(g, "userTile0");
        verify(tile !== null);
        wait(100);
        // ~/.face.icon (lo controla cada usuario; un FIFO ahí bloquearía todas las imágenes) no se abre nunca: se
        // prueba el icono de AccountsService del usuario, que aquí no existe → iniciales.
        make({ icon: "/home/alice/.face.icon" });
        wait(100);
        make({ icon: "" });
        verify(find(g, "userTile0") !== null);
    }

    function test_strip_hidden_single_user_auto() {
        make({ users: 1, lastUser: "alice", expectUser: 0, cfg: { "userStrip": "auto" } });
        verify(!find(g, "userStrip").visible);
        make({ users: 1, lastUser: "alice", expectUser: 0 });
        verify(find(g, "userStrip").visible, "default 'always' shows a single user");
    }

    // ── Sesiones ────────────────────────────────────────────────────────────────────────
    function test_session_picker_keyboard() {
        make();
        g.expand();
        g.openSessions();
        compare(g.notchMode, "sessions");
        tryVerify(() => find(g, "sessionView").activeFocus);
        keyClick(Qt.Key_Down);
        keyClick(Qt.Key_Return);
        compare(g.sessionIndex, 2);
        compare(g.notchMode, "expanded");
        tryVerify(() => pw().input.activeFocus);
        g.openSessions();
        keyClick(Qt.Key_Up);
        keyClick(Qt.Key_Escape);
        compare(g.sessionIndex, 2, "Esc keeps the previous session");
        compare(g.notchMode, "expanded");
    }

    // ── Energía ─────────────────────────────────────────────────────────────────────────
    function test_power_requires_confirmation_and_cancel_is_default() {
        make();
        g.expand();
        g.requestPower("poweroff");
        compare(g.notchMode, "confirm");
        compare(be.powerCalls.length, 0, "nothing happens before confirming");
        tryVerify(() => find(g, "cancelButton").activeFocus, 1000, "Cancel has the focus");
        keyClick(Qt.Key_Return);
        compare(g.notchMode, "expanded");
        compare(be.powerCalls.length, 0, "Enter on the default button cancels");
    }

    function test_power_confirmed_with_keyboard() {
        make();
        g.expand();
        g.requestPower("reboot");
        tryVerify(() => find(g, "cancelButton").activeFocus);
        keyClick(Qt.Key_Right);
        verify(find(g, "confirmButton").activeFocus);
        keyClick(Qt.Key_Return);
        compare(be.powerCalls, ["reboot"]);
    }

    function test_power_escape_cancels() {
        make();
        g.expand();
        g.requestPower("poweroff");
        keyClick(Qt.Key_Escape);
        compare(g.notchMode, "expanded");
        compare(be.powerCalls.length, 0);
    }

    function test_power_button_click_opens_confirmation() {
        make();
        g.expand();
        clickItem(find(g, "poweroffButton"));
        compare(g.notchMode, "confirm");
        compare(g.pendingPower, "poweroff");
        clickItem(find(g, "confirmButton"));
        compare(be.powerCalls, ["powerOff"]);
    }

    function test_unavailable_power_actions_hidden() {
        make({ backend: { canPowerOff: false, canReboot: false } });
        g.expand();
        verify(!find(g, "poweroffButton").visible);
        verify(!find(g, "rebootButton").visible);
        g.requestPower("poweroff");
        compare(g.notchMode, "expanded", "requestPower ignored when unavailable");
    }

    function test_suspend_opt_in() {
        make({ cfg: { "showSuspend": "true" } });
        g.expand();
        verify(find(g, "suspendButton").visible);
        make({ cfg: { "showSuspend": "true" }, backend: { canSuspend: false } });
        g.expand();
        verify(!find(g, "suspendButton").visible, "hidden if SDDM says it cannot suspend");
    }

    // ── Indicadores, inactividad y pantallas ────────────────────────────────────────────
    function test_caps_lock_indicator() {
        make();
        g.expand();
        verify(!find(g, "capsIndicator").visible);
        kb.capsLock = true;
        verify(find(g, "capsIndicator").visible);
    }

    function test_idle_collapse_wipes_password() {
        make({ cfg: { "notchIdleCollapse": "5" } });
        typeText("half");
        tryCompare(g, "notchMode", "compact", 7000);
        compare(pw().text, "");
    }

    function test_idle_collapse_with_a_resting_pointer_and_moving_waves() {
        make({ cfg: { "notchIdleCollapse": "5", "animations": "true" } });
        mouseMove(g, 300, 400);
        mouseMove(g, 310, 410);
        typeText("half");
        tryCompare(g, "notchMode", "compact", 7000);
        compare(pw().text, "");
    }

    function test_secondary_screen_primary_mode() {
        make({ primary: false, screenCount: 2, cfg: { "multiMonitor": "primary" } });
        verify(!find(g, "notch").visible);
        verify(!find(g, "userStrip").visible);
        keyClick("a");
        compare(g.notchMode, "compact");
        make({ primary: false, screenCount: 2 });
        verify(find(g, "notch").visible, "default 'all' shows login on every screen");
    }

    // Fase D (L8): con una sola pantalla, aunque SDDM no la marque como principal, hay formulario y teclado.
    function test_single_screen_without_primary_still_logs_in() {
        make({ primary: false, screenCount: 1, cfg: { "multiMonitor": "primary" } });
        verify(find(g, "notch").visible);
        keyClick(Qt.Key_Return);
        compare(g.notchMode, "expanded");
        typeText("pw");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1);
    }

    // ── Configuración ───────────────────────────────────────────────────────────────────
    function test_invalid_config_falls_back() {
        make({ cfg: {
                "notchExpandedWidth": "abc", "notchRadius": "-40", "accentColor": "#zzz", "blurRadius": "1e9",
                "clockFormat": "25h", "userStrip": "sideways", "animations": "maybe", "uiScale": "0",
                "background": "../../etc/shadow", "showSuspend": "yes"
            } });
        const st = g.style;
        compare(st.notchExpandedWidth, 440);
        compare(st.notchRadius, 4, "clamped to minimum");
        compare(st.accent.toString(), "#a9bdff");
        compare(st.blurRadius, 100);
        compare(st.clock24h, true);
        compare(st.userStrip, "always");
        compare(st.animate, true, "unparseable bool → default");
        compare(st.uiScale, 0.5);
        compare(st.background.toString(), "", "path with .. rejected");
        compare(st.showSuspend, true);
    }

    function test_config_list_values_are_joined() {
        // QSettings convierte «dddd, d MMMM» sin comillas en una lista
        make({ cfg: { "dateFormat": ["dddd", "d MMMM"] } });
        compare(g.style.dateFormat, "dddd, d MMMM");
    }

    function test_remote_background_rejected() {
        make({ cfg: { "background": "https://example.com/a.jpg" } });
        compare(g.style.background.toString(), "");
        ignoreWarning(new RegExp("Cannot open: file:///nonexistent/wall.jpg"));
        ignoreWarning(new RegExp("background image could not be loaded"));
        make({ cfg: { "background": "/nonexistent/wall.jpg" } });
        tryVerify(() => g.background.wallpaperFailed, 2000);
        verify(!g.background.wallpaperReady);
    }

    function test_animations_off_gives_zero_durations() {
        make();
        compare(g.style.dur(400), 0);
        make({ cfg: { "animations": "true", "animationSpeed": "2" } });
        compare(g.style.dur(400), 200);
    }

    function test_user_strip_appearance_keys() {
        make({ cfg: { "userNames": "false", "userInactiveOpacity": "0.3", "userStripMargin": "120" } });
        const strip = find(g, "userStrip");
        compare(strip.anchors.bottomMargin, g.style.px(120));
        const tile = find(g, "userTile0");
        tryCompare(tile, "opacity", 0.3);
        compare(find(g, "userTile1").opacity, 1, "selected tile stays opaque");
    }

    function test_clock_offset_and_font_scale() {
        make();
        const clock = find(g, "clock");
        const x0 = clock.x;
        const y0 = clock.y;
        const field = pw().input;
        const fs0 = field.font.pixelSize;
        make({ cfg: { "clockOffsetX": "-100", "clockOffsetY": "40", "fontScale": "1.5" } });
        const clock2 = find(g, "clock");
        compare(clock2.x, x0 - g.style.px(100));
        compare(clock2.y, y0 + g.style.px(40));
        fuzzyCompare(pw().input.font.pixelSize, fs0 * 1.5, 1);
    }

    function test_scale_follows_resolution() {
        make();
        g.width = 3840;
        g.height = 2160;
        compare(g.style.unit, 2);
        g.width = 1366;
        g.height = 768;
        verify(Math.abs(g.style.unit - 0.7111) < 0.001);
        g.width = 1080;
        g.height = 1920;
        compare(g.style.unit, 1, "portrait keeps the landscape scale");
    }

    // ── Fase D (L7): autenticación lenta, respuestas tardías y avisos de PAM ──────────────
    function test_no_second_login_while_sddm_has_not_answered() {
        // SDDM 0.21 descarta otro login mientras uno sigue en curso: reenviarlo sólo haría esperar otra vez.
        make({ cfg: { "authTimeout": "5" } });
        typeText("pw");
        keyClick(Qt.Key_Return);
        tryCompare(g, "authState", "idle", 7000);
        verify(g.attemptPending);
        keyClick(Qt.Key_Return);
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1, "ni con Intro repetido");
        compare(g.messageKind, "info");
        verify(g.message.indexOf("Still waiting") === 0);
        be.loginFailed();                              // la respuesta tardía llega
        compare(g.authState, "failed");
        verify(!g.attemptPending);
        compare(pw().text, "");
        typeText("pw2");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 2, "y entonces sí se puede volver a intentar");
    }

    // Fase D.1: con el intento pendiente, la respuesta tardía de SDDM será para ese usuario y esa sesión; cambiarlos en
    // pantalla engañaría. La interfaz sigue respondiendo (energía, Esc, escribir) y se desbloquea con la respuesta.
    function test_pending_attempt_keeps_user_and_session() {
        make({ cfg: { "authTimeout": "5" } });
        typeText("pw");
        keyClick(Qt.Key_Return);
        tryCompare(g, "authState", "idle", 7000);
        verify(g.attemptPending);
        g.selectUser(2, false);
        compare(g.currentLogin, "bruno");
        g.selectUser(-1, false);
        verify(!g.manualEntry);
        verify(find(g, "userStrip").locked);
        g.openSessions();
        compare(g.notchMode, "expanded");
        verify(!find(g, "sessionButton").enabled);
        compare(g.sessionIndex, 1);
        // Responde: energía (con confirmación), y el campo admite texto.
        g.requestPower("reboot");
        compare(g.notchMode, "confirm");
        keyClick(Qt.Key_Escape);
        compare(g.notchMode, "expanded");
        compare(be.powerCalls.length, 0);
        tryVerify(() => pw().input.activeFocus);
        typeText("x");
        compare(pw().text.length, 3);
        be.loginFailed();
        verify(!g.attemptPending);
        verify(!find(g, "userStrip").locked);
        verify(find(g, "sessionButton").enabled);
        g.selectUser(2, false);
        compare(g.currentLogin, "chen");
    }

    // Fase D.1: qué ventana reclama el teclado con varias pantallas (lo real, en la VM).
    function test_keyboard_owner_window() {
        make({ primary: true, screenCount: 2, cfg: { "multiMonitor": "primary" } });
        verify(g.ownsKeyboard);
        make({ primary: false, screenCount: 2, cfg: { "multiMonitor": "primary" } });
        verify(!g.ownsKeyboard, "sin formulario no se queda el teclado");
        verify(!g.keyboardFollowsPointer, "sin formulario, el puntero no le da el teclado");
        make({ primary: false, screenCount: 2 });
        verify(g.loginUi);
        verify(!g.ownsKeyboard, "con 'all', la secundaria sólo lo toma si se pulsa en ella o se lleva el puntero");
        verify(g.keyboardFollowsPointer);
        make({ primary: false, screenCount: 1 });
        verify(g.ownsKeyboard, "una sola pantalla, aunque SDDM no la marque");
        // Observar las pulsaciones no quita clics: el mosaico y los botones siguen respondiendo.
        g.expand();
        clickItem(find(g, "sessionButton"));
        compare(g.notchMode, "sessions");
    }

    // 2026-12-07: dos vistas que se creían principales se quitaban el teclado a cada tecla. Tras tres intentos
    // seguidos se deja de insistir, y tras unos segundos de calma se vuelve a reclamar.
    function test_keyboard_reclaim_does_not_ping_pong() {
        make({ primary: true, screenCount: 2, cfg: { "multiMonitor": "primary" } });
        for (let i = 0; i < 6; ++i)
            g.reclaimKeyboard();
        compare(g.reclaims, 4, "pausado tras tres intentos");
        tryCompare(g, "reclaims", 0, 4500);
        g.reclaimKeyboard();
        compare(g.reclaims, 1);
    }

    function test_late_success_after_the_timeout_is_honoured() {
        make({ cfg: { "authTimeout": "5" } });
        typeText("pw");
        keyClick(Qt.Key_Return);
        tryCompare(g, "authState", "idle", 7000);
        be.loginSucceeded();
        compare(g.authState, "succeeded");
        verify(!g.attemptPending);
        compare(pw().text, "");
    }

    function test_pam_reason_is_not_replaced_by_incorrect_password() {
        make();
        typeText("pw");
        keyClick(Qt.Key_Return);
        be.informationMessage("The account is locked due to 3 failed logins.");
        be.informationMessage("(10 minutes left to unlock)");
        be.loginFailed();
        be.loginFailed();                              // SDDM 0.21 lo manda dos veces
        compare(g.messageKind, "error");
        compare(g.message, "The account is locked due to 3 failed logins. (10 minutes left to unlock)");
        // El genérico de SDDM no cuenta como motivo.
        typeText("pw");
        keyClick(Qt.Key_Return);
        be.informationMessage("Authentication failure");
        be.loginFailed();
        compare(g.message, "Incorrect password");
        compare(be.loginCount, 2);
    }

    function test_user_cannot_change_while_authenticating() {
        make();
        typeText("pw");
        keyClick(Qt.Key_Return);
        const before = g.userIndex;
        g.selectUser(0, false);
        compare(g.userIndex, before);
        compare(g.authState, "authenticating");
    }

    // ── Fase D (L4/D4): nada fuera de pantalla, en ninguna resolución ni estado ───────────
    function overflow(name) {
        const it = find(g, name);
        if (!it || !it.visible)
            return "";
        const p = it.mapToItem(g, 0, 0);
        const out = [];
        if (p.x < -0.5) out.push("izq " + Math.round(-p.x));
        if (p.y < -0.5) out.push("arriba " + Math.round(-p.y));
        if (p.x + it.width > g.width + 0.5) out.push("dcha " + Math.round(p.x + it.width - g.width));
        if (p.y + it.height > g.height + 0.5) out.push("abajo " + Math.round(p.y + it.height - g.height));
        return out.length ? name + " (" + out.join(", ") + ")" : "";
    }
    // 12 tamaños lógicos (escalados entero y fraccional: 3840×2160 a 2x = 1920×1080; 1920×1080 a 1,25x = 1536×864),
    // horizontales, ultra-anchos y verticales; valores por defecto y los extremos que permite el esquema.
    function test_everything_fits_on_screen() {
        const sizes = [[640, 480], [800, 600], [1024, 768], [1280, 720], [1366, 768], [1536, 864], [1920, 1080],
                       [2560, 1080], [3440, 1440], [1080, 1920], [768, 1024], [3840, 2160]];
        const cfgs = [{}, { "uiScale": "2", "fontScale": "1.5", "notchExpandedWidth": "720" },
                      { "uiScale": "0.5", "fontScale": "0.75" }, { "clockPosition": "bottom-right", "clockScale": "2" }];
        const report = [];
        for (const cfg of cfgs) {
            make({ cfg: cfg, users: 8 });
            kb.layouts = [{ shortName: "latam" }, { shortName: "us" }];
            for (const sz of sizes) {
                g.width = sz[0];
                g.height = sz[1];
                for (const mode of ["compact", "expanded", "sessions", "confirm"]) {
                    if (mode === "expanded") g.expand();
                    if (mode === "sessions") g.openSessions();
                    if (mode === "confirm") g.requestPower("poweroff");
                    if (mode === "compact") g.collapse();
                    for (let p = find(g, "notch"); p; p = p.parent)   // disposición asentada en cualquier renderizador
                        tryVerify(() => !isPolishScheduled(p), 2000);
                    wait(20);
                    const bad = ["notch", "clock", "userStrip", "loginPage", "sessionsPage", "confirmPage",
                                 "sessionButton", "poweroffButton", "layoutLabel"]
                        .map(n => overflow(n)).filter(s => s !== "");
                    if (find(g, "sessionButton").visible && find(g, "layoutLabel").visible
                        && overlaps(rectOf(find(g, "sessionButton")), rectOf(find(g, "layoutLabel"))))
                        bad.push("la sesión pisa las distribuciones");
                    if (bad.length)
                        report.push(JSON.stringify(cfg) + " " + sz.join("x") + " " + mode + ": " + bad.join("; "));
                }
                g.collapse();
            }
        }
        compare(report.join("\n"), "", "elementos fuera de la pantalla");
    }

    // ── Ondas de Login Edge ─────────────────────────────────────────────────────────────
    function test_waves_move_and_answer() {
        make({ cfg: { "animations": "true" } });
        const w = find(g, "edgeWaves");
        if (g.style.softwareRenderer) {
            verify(!w.moving, "el renderizador software las deja quietas");
            return;
        }
        verify(w.moving);
        const p0 = w.phase, shape = w.wave(6, 5, 0);
        tryVerify(() => w.phase > p0 + 0.1);
        verify(w.wave(6, 5, 0) !== shape);
        g.expand();
        tryCompare(w, "energy", 0, 5000);
        typeText("a");
        verify(w.energy > 0.3, "escribir las aviva");
        keyClick(Qt.Key_Return);
        verify(w.hurry, "corren mientras SDDM responde");
        be.loginFailed();
        verify(!w.hurry);
        tryVerify(() => Qt.colorEqual(w.tint, g.style.error), 2000, "un fallo las tiñe");
    }

    function test_wave_settings() {
        make({ cfg: { "waves": "false", "animations": "true" } });
        let w = find(g, "edgeWaves");
        verify(!w.visible && !w.moving, "apagadas no gastan nada");
        make({ cfg: { "waveSpeed": "0", "animations": "true" } });
        w = find(g, "edgeWaves");
        verify(w.visible && !w.moving);
        make({ cfg: { "waveReact": "false", "animations": "true", "waveColor": "#40c0a0" } });
        w = find(g, "edgeWaves");
        typeText("a");
        compare(w.energy, 0);
        keyClick(Qt.Key_Return);
        verify(!w.hurry);
        be.loginFailed();
        wait(400);
        compare(w.tint.toString(), "#40c0a0", "ni el error las cambia");
        // Fuera de rango o ilegible: acotado o al valor por defecto, como el resto.
        make({ cfg: { "waveSize": "9", "waveOpacity": "0", "waveSpeed": "-3", "waveColor": "azul" } });
        compare([g.style.waveSize, g.style.waveOpacity, g.style.waveSpeed], [2, 0.25, 0]);
        compare(g.style.waveColor.toString(), "#a9bdff");
    }

    function test_wave_size_scales_the_outline() {
        const bottom = size => {
            make({ cfg: { "waveSize": size } });
            const w = find(g, "edgeWaves");
            return w.wave(10, 0, 0).split(" ").map(p => Number(p.split(",")[1])).reduce((a, b) => Math.max(a, b)) - w.height;
        };
        const one = bottom("1");
        verify(one > 0);
        fuzzyCompare(bottom("2"), 2 * one, 0.1);
    }

    function test_waves_stay_still_without_animations() {
        make();
        const w = find(g, "edgeWaves");
        typeText("abc");
        wait(150);
        compare(w.phase, 0);
        compare(w.energy, 0);
    }

    // El contorno queda siempre por fuera de la silueta y muere en el borde de la pantalla, a cualquier tamaño.
    function test_waves_stay_attached_to_the_screen_edge() {
        make();
        for (const cfg of [{}, { "notchRadius": "48", "notchShoulder": "0" }, { "notchRadius": "4", "notchShoulder": "24", "uiScale": "2" }]) {
            make({ cfg: cfg });
            const v = find(g, "edgeWaves");
            for (const mode of ["compact", "expanded"]) {
                if (mode === "expanded")
                    g.expand();
                settle();
                const a = v.at(-v.half, 0), b = v.at(v.half, 0), c = v.at(0, 5);
                fuzzyCompare(a.x, 0, 0.1);
                fuzzyCompare(a.y, 0, 0.1);
                fuzzyCompare(b.x, v.width, 0.1);
                fuzzyCompare(b.y, 0, 0.1);
                fuzzyCompare(c.y, v.height + 5, 0.1);
                verify(v.wave(11, 8, 0).indexOf("NaN") < 0);
            }
        }
    }

    // ── Cuentas de sistema (los 32 nixbld de Nix tienen UID de persona) ─────────────────
    function test_system_accounts_are_not_offered() {
        make({ lastUser: "nadie" , users: 2, expectUser: 0 });
        for (let i = 1; i <= 32; i++)
            us.append({ name: "nixbld" + i, realName: "Nix build user " + i, homeDir: "/var/empty", icon: "", needsPassword: true });
        compare(g.userCount, 34);
        compare(g.listedCount, 2);
        verify(find(g, "userTile1").visible);
        verify(!find(g, "userTile2").visible);
        const strip = find(g, "userStrip");
        strip.forceActiveFocus();
        keyClick(Qt.Key_Left);
        compare(g.userIndex, 1, "de la primera a la última persona, sin pasar por ellas");
        g.selectUser(5, false);
        compare(g.userIndex, 1, "no se pueden elegir");
        // Una persona cuyo nombre empieza igual sigue en la lista.
        us.append({ name: "nixbldona", realName: "", homeDir: "/home/nixbldona", icon: "", needsPassword: true });
        compare(g.listedCount, 3);
    }

    function test_only_system_accounts_means_manual_entry() {
        make({ users: 0 });
        us.append({ name: "nixbld1", realName: "", homeDir: "/var/empty", icon: "", needsPassword: true });
        compare(g.userCount, 1);
        verify(g.manualEntry);
        verify(!find(g, "userStrip").visible);
    }

    // ── Greeter en Wayland (weston kiosk, como el de Ryoku) ─────────────────────────────
    function test_wayland_every_view_has_the_form() {
        // Con un monitor fijado, weston apila las dos vistas en él: la que se ve puede no ser la «principal».
        make({ wayland: true, primary: false, screenCount: 2, cfg: { "multiMonitor": "primary" } });
        verify(g.loginUi);
        verify(find(g, "notch").visible);
        typeText("pw");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1);
    }

    function test_drawn_pointer_only_on_wayland() {
        make({ wayland: false });
        mouseMove(g, 200, 300);
        verify(!find(g, "drawnPointer").visible);
        make({ wayland: true });
        g.expand();
        mouseMove(g, 210, 310);
        mouseMove(g, 220, 320);
        const p = find(g, "drawnPointer");
        tryVerify(() => p.visible);
        compare(Math.round(p.x), 220);
        compare(Math.round(p.y), 320);
        clickItem(find(g, "poweroffButton"));
        compare(g.notchMode, "confirm", "no se interpone en los clics");
    }

    function test_keyboard_layouts() {
        make({ wayland: false });
        verify(!find(g, "layoutLabel").visible, "con una sola no se enseña nada");
        kb.layouts = [{ shortName: "latam" }, { shortName: "us<b>" }];
        kb.currentLayout = 1;
        g.expand();
        verify(find(g, "layoutLabel").visible);
        compare(g.layouts.codes, ["LATAM", "USB"], "limpias de marcado");
        compare(g.layouts.current, 1);
        verify(!find(g, "layoutHint").visible, "SDDM no dice con qué tecla se cambian");
        make({ wayland: true });
        const l = g.layouts;
        l.parse('Section "InputClass"\n  Option "XkbLayout" "latam,us"\n  Option "XkbVariant" ","\n'
                + '  Option "XkbOptions" "compose:menu,grp:win_space_toggle"\nEndSection\n');
        compare(l.codes, ["LATAM", "US"]);
        compare(l.current, -1, "en Wayland no se sabe cuál está activa");
        compare(l.chord, "Super+Space");
        g.expand();
        verify(find(g, "layoutHint").visible);
        l.parse('Option "XkbLayout" "de"');
        verify(!l.several);
        verify(!find(g, "layoutLabel").visible && !find(g, "layoutHint").visible);
        l.parse('Option "XkbLayout" "es,us"');
        compare(l.chord, "Alt+Shift", "la que añade ryoku-greeter si no hay ninguna");
        l.parse("");
        compare(l.codes, []);
    }

    // ── Fase D.1: teclado virtual (doble del InputPanel; el real, en tests/qml-vk) ──────────
    readonly property url mockPanel: Qt.resolvedUrl("../../tools/harness/MockInputPanel.qml")
    readonly property url absentPanel: Qt.resolvedUrl("../fixtures/qml/AbsentKeyboard.qml")
    function kbd() {
        return find(g, "keyboardDock");
    }
    function settle() {
        for (let p = find(g, "notch"); p; p = p.parent)
            tryVerify(() => !isPolishScheduled(p), 2000);
        wait(20);
    }
    function rectOf(item) {
        const p = item.mapToItem(g, 0, 0);
        return { x: p.x, y: p.y, w: item.width, h: item.height };
    }
    function overlaps(a, b) {
        return a.x < b.x + b.w - 0.5 && b.x < a.x + a.w - 0.5 && a.y < b.y + b.h - 0.5 && b.y < a.y + a.h - 0.5;
    }

    function test_keyboard_absent_module_is_silent() {
        failOnWarning(/./);  // ni «module is not installed» ni nada: el registro lo juzga la prueba previa
        make({ keyboard: absentPanel });
        compare(g.keyboardComponent, null);
        compare(kbd().panel, null);
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        verify(!find(g, "keyboardButton").visible);
        g.toggleKeyboard();
        verify(!g.keyboardShown);
        typeText("secret");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1, "el teclado físico sigue funcionando");
        compare(be.lastPasswordLength, 6);
    }

    function test_keyboard_needs_its_input_method() {
        // El módulo real (si existe) sin QT_IM_MODULE=qtvirtualkeyboard: como InputMethod vacío o el greeter Wayland.
        make();
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        wait(100);
        verify(!g.keyboardAvailable, "sin su contexto de entrada, el teclado virtual no escribe");
        verify(!find(g, "keyboardButton").visible);
        g.toggleKeyboard();
        verify(!g.keyboardShown);
        verify(!kbd().visible);
    }

    function test_keyboard_hidden_by_default_and_focus_does_not_open_it() {
        make({ keyboard: mockPanel });
        verify(g.keyboardAvailable);
        verify(!g.keyboardShown);
        verify(!kbd().visible);
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        mouseClick(pw().input);
        settle();
        verify(!g.keyboardShown, "enfocar o pulsar la contraseña no lo abre");
        verify(!kbd().visible);
        verify(find(g, "keyboardButton").visible, "el botón está en Login Edge");
    }

    function test_keyboard_button_opens_and_closes_it() {
        make({ keyboard: mockPanel });
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        const button = find(g, "keyboardButton");
        compare(button.label, "Show on-screen keyboard");
        clickItem(button);
        verify(g.keyboardShown);
        settle();
        tryCompare(kbd(), "y", g.height - kbd().height);
        verify(kbd().visible && kbd().panel.requested);
        verify(pw().input.activeFocus, "las teclas virtuales van al campo");
        compare(button.label, "Hide on-screen keyboard");
        clickItem(button);
        verify(!g.keyboardShown);
        tryVerify(() => !kbd().visible);
        verify(!kbd().panel.requested);
        verify(pw().input.activeFocus);
        // Con el teclado del ordenador: Tab hasta el botón, Intro.
        button.forceActiveFocus();
        keyClick(Qt.Key_Return);
        verify(g.keyboardShown);
        verify(pw().input.activeFocus, "el foco vuelve al campo");
    }

    function test_keyboard_repeated_open_close() {
        make({ keyboard: mockPanel });
        g.expand();
        tryVerify(() => pw().input.activeFocus);
        for (let i = 0; i < 40; i++) {
            g.toggleKeyboard();
            compare(g.keyboardShown, i % 2 === 0);
            verify(pw().input.activeFocus);
        }
        verify(!g.keyboardShown);
        tryVerify(() => !kbd().visible);
        compare(kbd().y, g.height);
        typeText("abc");
        compare(pw().text.length, 3);
    }

    function test_physical_keyboard_with_virtual_keyboard_open() {
        make({ keyboard: mockPanel });
        g.expand();
        g.toggleKeyboard();
        tryVerify(() => pw().input.activeFocus);
        typeText("secret");
        compare(pw().text.length, 6);
        keyClick(Qt.Key_Escape);
        compare(pw().text, "", "Esc borra");
        verify(g.keyboardShown);
        typeText("secret");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1);
        compare(be.lastPasswordLength, 6);
        compare(be.lastSession, 1);
        // Tab sigue recorriendo los controles, también el botón del teclado.
        be.loginFailed();
        tryVerify(() => pw().input.activeFocus);
        keyClick(Qt.Key_Tab);
        verify(find(g, "sessionButton").activeFocus);
        keyClick(Qt.Key_Tab);
        verify(find(g, "keyboardButton").activeFocus);
        keyClick(Qt.Key_Tab);
        verify(find(g, "suspendButton").activeFocus || find(g, "rebootButton").activeFocus);
    }

    function test_keyboard_follows_pages_users_and_sessions() {
        make({ keyboard: mockPanel });
        g.expand();
        g.toggleKeyboard();
        verify(g.keyboardShown);
        // Selector de sesiones: el teclado se aparta y vuelve al elegir.
        g.openSessions();
        verify(!g.keyboardShown);
        verify(g.keyboardRequested);
        keyClick(Qt.Key_Down);
        keyClick(Qt.Key_Return);
        compare(g.sessionIndex, 2);
        verify(g.keyboardShown);
        tryVerify(() => pw().input.activeFocus);
        // Confirmación de energía: igual.
        g.requestPower("reboot");
        verify(!g.keyboardShown);
        keyClick(Qt.Key_Escape);
        verify(g.keyboardShown);
        // Cambio de usuario (clic en la tira, que sigue visible encima del teclado).
        typeText("secret");
        const strip = find(g, "userStrip");
        settle();
        verify(strip.visible);
        verify(rectOf(strip).y + strip.height <= rectOf(kbd()).y + 0.5, "la tira queda encima del teclado");
        g.selectUser(2, false);
        compare(pw().text, "", "cambiar de usuario borra la contraseña");
        verify(g.keyboardShown);
        tryVerify(() => pw().input.activeFocus);
        // Usuario sin contraseña: no hay campo, ni teclado ni botón.
        us.setProperty(0, "needsPassword", false);
        g.selectUser(0, false);
        verify(!g.keyboardShown);
        verify(!find(g, "keyboardButton").visible);
        g.selectUser(1, false);
        verify(g.keyboardShown, "con otro usuario con contraseña, vuelve");
        // Entrada manual: también sirve para el nombre de usuario.
        g.selectUser(-1, false);
        verify(g.manualEntry);
        verify(g.keyboardShown);
        tryVerify(() => un().input.activeFocus);
        // Recoger Login Edge (Esc con el campo vacío) lo cierra del todo.
        keyClick(Qt.Key_Escape);
        verify(g.notchMode === "compact");
        verify(!g.keyboardShown);
        verify(!g.keyboardRequested);
        g.expand();
        verify(!g.keyboardShown, "no se reabre solo");
    }

    function test_keyboard_closes_on_idle_collapse() {
        make({ keyboard: mockPanel, cfg: { "notchIdleCollapse": "5" } });
        g.expand();
        g.toggleKeyboard();
        verify(g.keyboardShown);
        typeText("se");
        tryCompare(g, "notchMode", "compact", 7000);
        verify(!g.keyboardShown && !g.keyboardRequested);
        compare(pw().text, "");
    }

    function test_keyboard_during_pending_authentication() {
        make({ keyboard: mockPanel, cfg: { "authTimeout": "5" } });
        g.expand();
        g.toggleKeyboard();
        typeText("secret");
        keyClick(Qt.Key_Return);
        compare(g.authState, "authenticating");
        verify(g.keyboardShown, "el teclado no salta mientras se espera");
        tryCompare(g, "authState", "idle", 7000);
        verify(g.attemptPending);
        verify(g.keyboardShown);
        typeText("secret");
        keyClick(Qt.Key_Return);
        compare(be.loginCount, 1, "nada de reenviar mientras SDDM no responde");
        g.toggleKeyboard();
        g.toggleKeyboard();
        verify(g.keyboardShown, "sigue respondiendo");
        be.loginFailed();
        compare(g.authState, "failed");
        verify(g.keyboardShown);
        tryVerify(() => pw().input.activeFocus);
    }

    function test_keyboard_only_where_the_form_is() {
        make({ keyboard: mockPanel, primary: false, screenCount: 2, cfg: { "multiMonitor": "primary" } });
        verify(!g.loginUi);
        compare(kbd().panel, null, "sin formulario no hay panel (con multiMonitor=primary, sólo la principal)");
        verify(!g.keyboardAvailable);
        make({ keyboard: mockPanel, primary: false, screenCount: 1, cfg: { "multiMonitor": "primary" } });
        verify(g.keyboardAvailable, "la única pantalla puede cargarlo si no viene marcada como principal");
    }

    // Con el teclado abierto, nada se solapa ni se sale: Login Edge, el teclado, la tira y el reloj. Donde no cabe un
    // teclado usable (pantalla diminuta con escala alta), no se ofrece.
    function test_keyboard_layout_never_overlaps() {
        const sizes = [[640, 480], [800, 600], [1024, 768], [1280, 720], [1366, 768], [1536, 864], [1920, 1080],
                       [2560, 1080], [3440, 1440], [1080, 1920], [768, 1024], [3840, 2160]];
        const cfgs = [{}, { "uiScale": "2", "fontScale": "1.5", "notchExpandedWidth": "720" },
                      { "uiScale": "0.5", "fontScale": "0.75" }, { "clockPosition": "bottom-right", "clockScale": "2" },
                      { "clockPosition": "center", "avatarSize": "128" }, { "clockPosition": "top-left" }];
        const report = [];
        let offered = 0;
        for (const cfg of cfgs) {
            make({ cfg: cfg, users: 8, keyboard: mockPanel });
            for (const manual of [false, true]) {
                for (const sz of sizes) {
                    g.width = sz[0];
                    g.height = sz[1];
                    g.selectUser(manual ? -1 : 1, false);
                    g.keyboardRequested = true;
                    settle();
                    const tag = JSON.stringify(cfg) + " " + sz.join("x") + (manual ? " manual" : "");
                    if (!g.keyboardShown) {
                        if (g.keyboardFits)
                            report.push(tag + ": cabe pero no se ve");
                        else if (find(g, "keyboardButton").visible)
                            report.push(tag + ": no cabe y aun así se ofrece");
                        g.collapse();
                        continue;
                    }
                    offered++;
                    tryCompare(kbd(), "y", g.height - kbd().height);
                    const items = { "notch": find(g, "notch"), "keyboard": kbd(), "userStrip": find(g, "userStrip"),
                                    "clock": find(g, "clock") };
                    const shown = Object.keys(items).filter(k => items[k].visible);
                    for (const k of shown) {
                        const r = rectOf(items[k]);
                        if (r.x < -0.5 || r.y < -0.5 || r.x + r.w > g.width + 0.5 || r.y + r.h > g.height + 0.5)
                            report.push(tag + ": " + k + " fuera de la pantalla");
                    }
                    for (let i = 0; i < shown.length; i++)
                        for (let j = i + 1; j < shown.length; j++)
                            if (overlaps(rectOf(items[shown[i]]), rectOf(items[shown[j]])))
                                report.push(tag + ": " + shown[i] + " pisa " + shown[j]);
                    if (kbd().height < 140 - 0.5)
                        report.push(tag + ": teclado demasiado bajo (" + Math.round(kbd().height) + ")");
                    if (!(manual ? un() : pw()).input.activeFocus)
                        report.push(tag + ": el campo perdió el foco");
                    g.collapse();
                }
            }
        }
        compare(report.join("\n"), "", "disposición con el teclado virtual");
        verify(offered > 100, "se probó con el teclado abierto en casi todos los casos (" + offered + ")");
    }
}
