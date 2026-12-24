pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Window

/*
 * La pantalla de inicio de sesión completa, sin dependencias de SDDM: todo llega por propiedades.
 * `Main.qml` la conecta al contexto real del greeter; las pruebas, a objetos simulados con la
 * misma forma (tests/harness).
 *
 *   users        modelo con roles name, realName, icon, needsPassword (+ lastUser, lastIndex)
 *   sessions     modelo con roles name, file (+ lastIndex)
 *   backend      login(user, password, sessionIndex), powerOff(), reboot(), suspend(),
 *                canPowerOff/canReboot/canSuspend, señales loginSucceeded/loginFailed/
 *                informationMessage(message)
 *   keyboardState capsLock, layouts, currentLayout
 *   cfg          mapa de configuración (claves de theme.conf)
 *
 * Seguridad: la contraseña sólo vive en el TextInput y en la llamada a `backend.login`. No se
 * registra, no se copia a otras propiedades, y se borra (con su historial de deshacer) al
 * fallar, al acertar, al cambiar de usuario, con Esc y al recogerse por inactividad.
 */
FocusScope {
    id: root

    property var users: null
    property var sessions: null
    property var backend: null
    property var keyboardState: null
    property var cfg: null
    property bool primary: true
    /** Pantallas que ve el greeter. Con una sola, el inicio de sesión está siempre en ella (fase D, L8). */
    // qmllint disable missing-property
    property int screenCount: Qt.application.screens.length  // existe en ejecución (QQuickApplication); qmllint no lo conoce
    // qmllint enable missing-property

    /**
     * Greeter en Wayland: cada ventana la coloca el compositor, no SDDM. El weston kiosk de Ryoku, con un monitor
     * fijado (`app-ids`), pone las de TODAS las pantallas en ése, una encima de otra, y sólo se ve una: no se puede
     * saber cuál. Por eso ahí todas llevan formulario y ninguna reclama el teclado, que weston da a la visible.
     */
    property bool wayland: Qt.platform.pluginName.startsWith("wayland")
    // SDDM no pide profundidad de color y, con weston, Qt elegía RGB565: el fondo salía a bandas (Radeon, Qt 6.12). Un
    // color de ventana con alfa hace que Qt pida 8 bits por canal. Sólo vale antes de mostrarla, y SDDM carga el tema
    // antes. No se transparenta nada: el fondo del tema es opaco.
    Window.onWindowChanged: {
        if (wayland && Window.window)
            Window.window.color = "transparent";
    }

    // ── Estado (público: lo leen las pruebas) ───────────────────────────────────────────
    property int userIndex: -1
    property bool manualEntry: false
    property int sessionIndex: 0
    /** compact | expanded | sessions | confirm */
    property string notchMode: "compact"
    /** idle | authenticating | failed | succeeded */
    property string authState: "idle"
    property string message: ""
    /** "" | error | info */
    property string messageKind: ""
    /** "" | poweroff | reboot | suspend */
    property string pendingPower: ""
    /** true cuando init() eligió usuario y sesión iniciales. */
    property bool ready: false
    /**
     * Hay un `login` enviado al que SDDM aún no ha respondido (dura más que el timeout de la interfaz). SDDM 0.21
     * descarta en silencio otro `login` mientras una autenticación sigue en curso («Existing authentication ongoing,
     * aborting»), así que reenviar no serviría: se espera a su respuesta (fase D, L7).
     */
    property bool attemptPending: false
    /** Avisos de PAM recibidos durante el intento en curso (p. ej. la cuenta bloqueada por faillock). */
    property string attemptInfo: ""

    // ── Teclado virtual (opcional, fase D.1) ────────────────────────────────────────────
    /**
     * Componente del teclado (VirtualKeyboard.qml, el único archivo que importa QtQuick.VirtualKeyboard). Si el módulo
     * no está instalado, `Qt.createComponent` falla EN SILENCIO (sin avisos en el registro: comprobado en Qt 6.12) y
     * el greeter sigue sin teclado ni botón. Interno; las pruebas lo cambian por dobles y la vista previa lo deja
     * vacío (sin teclado: ni lo necesita ni carga el módulo).
     */
    property url keyboardSource: Qt.resolvedUrl("VirtualKeyboard.qml")
    readonly property Component keyboardComponent: {
        if (!keyboardLoader.active || keyboardSource.toString() === "")
            return null;
        const c = Qt.createComponent(keyboardSource);
        return c.status === Component.Ready ? c : null;
    }
    /** El usuario lo abrió con el botón de Login Edge. Oculto por defecto: enfocar un campo no lo abre. */
    property bool keyboardRequested: false
    /** Hay teclado utilizable: el módulo cargó y el contexto de entrada de Qt es el suyo (no con InputMethod vacío). */
    // qmllint disable missing-property
    readonly property bool keyboardAvailable: keyboardDock.panel !== null && !!keyboardDock.panel.usable
    // qmllint enable missing-property
    /** Proporción ancho/alto del panel (estilo por defecto de Qt: 2560×800); se mide al cargarlo. */
    property real keyboardAspect: 3.2
    /** Alto máximo: como mucho el 40 % de la pantalla, y nunca encima de Login Edge desplegado. */
    readonly property real keyboardMaxHeight: Math.min(height * 0.4, height - formBottom - st.px(16))
    readonly property real keyboardWidth: Math.max(0, Math.min(width, keyboardMaxHeight * keyboardAspect))
    /** Con menos de esto las teclas no se pueden pulsar: en pantallas diminutas con escala alta no se ofrece. */
    readonly property bool keyboardFits: keyboardMaxHeight >= 140
    /** Para escribir hace falta un campo: no con un usuario sin contraseña. */
    readonly property bool keyboardUseful: needsPassword || manualEntry
    /** En pantalla ahora mismo: sólo con la página de inicio de sesión de Login Edge desplegada. */
    readonly property bool keyboardShown: keyboardRequested && keyboardAvailable && keyboardFits && keyboardUseful
                                          && root.Window.active && loginUi && notchMode === "expanded"
    /** Borde superior del teclado (la altura de la pantalla si no se ve): el resto de la disposición queda encima. */
    readonly property real keyboardTop: keyboardShown ? height - keyboardDock.height : height
    /** Borde inferior de Login Edge con la página de inicio de sesión (su tamaño final, no el animado). */
    readonly property real formBottom: loginPage.implicitHeight + st.px(34)
    /** Borde superior de la tira de usuarios (su posición final). */
    readonly property real stripTop: keyboardTop - st.px(st.userStripMargin) - strip.implicitHeight

    readonly property alias style: st
    readonly property alias background: bg
    // Con `multiMonitor: primary`, sólo la principal; pero si SDDM no marca ninguna (o la marca tarde) y sólo hay una
    // pantalla, el formulario no puede desaparecer de todas. En Wayland va en todas (ver `wayland`).
    readonly property bool loginUi: primary || st.multiMonitor === "all" || screenCount <= 1 || wayland

    Style {
        id: st
        source: root.cfg
        screenWidth: root.width > 0 ? root.width : 1920
        screenHeight: root.height > 0 ? root.height : 1080
        softwareRenderer: root.GraphicsInfo.api === GraphicsInfo.Software
        bundledFont: interFont.status === FontLoader.Ready ? interFont.name : ""
    }

    FontLoader {
        id: interFont
        source: Qt.resolvedUrl("../assets/fonts/InterVariable.ttf")
    }

    // ── Espejo de los modelos (acceso por índice desde JS) ──────────────────────────────
    component UserEntry: QtObject {
        required property var model
        readonly property string name: model.name ?? ""
        readonly property string realName: model.realName ?? ""
        readonly property string icon: model.icon ?? ""
        /**
         * Cuenta de sistema con UID de persona, que SDDM lista igual: los nixbld1…32 de Nix y las que tienen por carpeta
         * un directorio vacío a propósito. Nadie inicia sesión con ellas.
         */
        readonly property bool system: /^nixbld[0-9]+$/.test(name)
                                       || ["/var/empty", "/nonexistent", "/dev/null"].indexOf(model.homeDir ?? "") >= 0
        readonly property bool needsPassword: model.needsPassword ?? true
    }
    component SessionEntry: QtObject {
        required property var model
        readonly property string name: model.name ?? ""
        readonly property string file: model.file ?? ""
    }
    Instantiator {
        id: userList
        model: root.users
        delegate: UserEntry {}
        function entry(i: int): UserEntry {
            return objectAt(i) as UserEntry;
        }
    }
    Instantiator {
        id: sessionList
        model: root.sessions
        delegate: SessionEntry {}
        function entry(i: int): SessionEntry {
            return objectAt(i) as SessionEntry;
        }
    }

    /** Usuarios del modelo de SDDM; los índices (`userIndex`) son de este modelo. */
    readonly property int userCount: userList.count
    /** Índices de los que se enseñan: sin cuentas de sistema. */
    readonly property var listedUsers: {
        const out = [];
        for (let i = 0; i < userCount; i++) {
            const u = userList.entry(i);
            if (u && !u.system)
                out.push(i);
        }
        return out;
    }
    readonly property int listedCount: listedUsers.length
    readonly property int sessionCount: sessionList.count
    readonly property UserEntry currentUser: !manualEntry && userIndex >= 0 && userIndex < userCount ? userList.entry(userIndex) : null
    readonly property string currentLogin: manualEntry ? usernameField.text.trim() : (currentUser ? currentUser.name : "")
    readonly property string displayName: manualEntry ? "" : currentUser ? (currentUser.realName !== "" ? currentUser.realName : currentUser.name) : ""
    readonly property bool needsPassword: manualEntry || !currentUser || currentUser.needsPassword
    /** Sin usuarios listados la entrada manual es obligatoria, diga lo que diga `manualUser`. */
    readonly property bool manualAllowed: listedCount === 0 || st.manualUser === "always"
    readonly property string sessionName: {
        const s = sessionIndex >= 0 && sessionIndex < sessionCount ? sessionList.entry(sessionIndex) : null;
        return s ? s.name : "";
    }
    readonly property bool busy: authState === "authenticating" || authState === "succeeded"
    readonly property bool capsLock: !!(keyboardState && keyboardState.capsLock)

    function canDo(kind) {
        if (!backend)
            return false;
        if (kind === "poweroff")
            return st.showShutdown && !!backend.canPowerOff;
        if (kind === "reboot")
            return st.showRestart && !!backend.canReboot;
        if (kind === "suspend")
            return st.showSuspend && !!backend.canSuspend;
        return false;
    }

    // ── Inicialización ──────────────────────────────────────────────────────────────────
    function pickInitialUser() {
        if (listedCount === 0) {
            userIndex = -1;
            manualEntry = true;
            return;
        }
        const last = users && users.lastUser !== undefined ? String(users.lastUser) : "";
        const byName = last === "" ? undefined : listedUsers.find(i => userList.entry(i).name === last);
        const byIndex = users && listedUsers.indexOf(users.lastIndex) >= 0 ? users.lastIndex : listedUsers[0];
        userIndex = byName !== undefined ? byName : byIndex;
        manualEntry = false;
    }
    function pickInitialSession() {
        const li = sessions && sessions.lastIndex !== undefined ? Number(sessions.lastIndex) : 0;
        sessionIndex = li >= 0 && li < sessionCount ? li : 0;
    }
    function init() {
        pickInitialUser();
        pickInitialSession();
        if (st.notchStartExpanded && loginUi)
            expand();
        else
            root.forceActiveFocus();
        // Sólo recuentos: nada de nombres ni datos sensibles en el registro.
        console.info("sumi-sddm: ready users=" + listedCount + " sessions=" + sessionCount + " primary=" + primary + " clock=" + (st.clock24h ? "24h" : "12h") + " custom=" + st.customCount());
        ready = true;
        logScreen();
        claimTimer.restart();
    }
    Component.onCompleted: {
        // SDDM puede actualizar el recuento antes de destruir una vista secundaria. Se elige al crearla para
        // que esa vista no registre otro InputContext al quedar una sola pantalla.
        keyboardLoader.active = ownsKeyboard;
        Qt.callLater(init);
    }

    onListedUsersChanged: {
        if (listedCount === 0 || (!manualEntry && listedUsers.indexOf(userIndex) < 0))
            pickInitialUser();
    }
    Connections {
        target: sessionList
        function onCountChanged() {
            if (root.sessionIndex < 0 || root.sessionIndex >= root.sessionCount)
                root.pickInitialSession();
        }
    }

    // ── Acciones ────────────────────────────────────────────────────────────────────────
    function showMessage(text, kind) {
        message = text;
        messageKind = kind;
    }
    function clearMessage() {
        message = "";
        messageKind = "";
    }
    function wipe() {
        passwordField.wipe();
    }
    function primaryField() {
        if (manualEntry && usernameField.text.trim().length === 0)
            return usernameField.input;
        return needsPassword ? passwordField.input : loginButton;
    }
    function focusField() {
        if (notchMode !== "expanded")
            return;
        primaryField().forceActiveFocus();
    }
    function expand() {
        if (!loginUi)
            return;
        if (notchMode !== "expanded") {
            pendingPower = "";
            notchMode = "expanded";
        }
        focusField();
    }
    function collapse() {
        if (busy || !loginUi)
            return;
        wipe();
        clearMessage();
        if (authState === "failed")
            authState = "idle";
        pendingPower = "";
        keyboardRequested = false;  // se cierra con Login Edge (también por inactividad)
        notchMode = "compact";
        root.forceActiveFocus();
    }
    /** Botón de Login Edge: abre o cierra el teclado virtual, y deja el foco en el campo (allí van sus teclas). */
    function toggleKeyboard() {
        if (!keyboardAvailable || !loginUi)
            return;
        if (!fieldHasFocus())
            focusField();
        keyboardRequested = !keyboardRequested;
    }
    function selectUser(index, keepFocus) {
        // Con un intento pendiente en SDDM, su respuesta tardía sería para ese usuario y esa sesión: no se cambian.
        if (busy || attemptPending)
            return;
        if (index === -1) {
            if (!manualAllowed && listedCount > 0 && st.manualUser === "never")
                return;
            manualEntry = true;
            userIndex = -1;
            usernameField.wipe();
        } else {
            if (listedUsers.indexOf(index) < 0)
                return;
            manualEntry = false;
            userIndex = index;
        }
        wipe();
        clearMessage();
        authState = "idle";
        if (notchMode !== "expanded") {
            pendingPower = "";
            notchMode = "expanded";
        }
        if (!keepFocus)
            focusField();
    }
    function submit() {
        if (busy)
            return;
        if (!backend) {
            showMessage("The login service is unavailable", "error");
            return;
        }
        const login = currentLogin;
        if (login.length === 0) {
            showMessage("Enter your user name", "error");
            usernameField.input.forceActiveFocus();
            return;
        }
        if (sessionCount === 0) {
            showMessage("No desktop sessions are installed", "error");
            return;
        }
        if (needsPassword && passwordField.text.length === 0) {
            showMessage("Enter your password", "info");
            shake.restart();
            passwordField.input.forceActiveFocus();
            return;
        }
        if (attemptPending) {
            // El intento anterior sigue abierto en SDDM: otro `login` se perdería sin respuesta.
            showMessage("Still waiting for the login service to answer the previous attempt", "info");
            return;
        }
        clearMessage();
        attemptInfo = "";
        attemptPending = true;
        authState = "authenticating";
        authTimer.restart();
        try {
            backend.login(login, needsPassword ? passwordField.text : "", sessionIndex);
        } catch (e) {
            authTimer.stop();
            attemptPending = false;
            authState = "idle";
            showMessage("The login service is unavailable", "error");
        }
    }
    /** Un aviso de PAM que dice más que el genérico «Authentication failure» (que SDDM envía en cada fallo). */
    function meaningfulInfo(text) {
        const t = String(text || "").trim();
        return t !== "" && !/^authentication failure\.?$/i.test(t);
    }
    function openSessions() {
        if (busy || attemptPending || !loginUi)
            return;
        notchMode = "sessions";
        sessionView.currentIndex = Math.max(0, Math.min(sessionIndex, sessionCount - 1));
        sessionView.forceActiveFocus();
    }
    function chooseSession(index) {
        if (index >= 0 && index < sessionCount)
            sessionIndex = index;
        notchMode = "expanded";
        focusField();
    }
    function requestPower(kind) {
        if (busy || !loginUi || !canDo(kind))
            return;
        pendingPower = kind;
        notchMode = "confirm";
        confirmTimer.restart();
        cancelButton.forceActiveFocus();
    }
    function confirmPower() {
        const kind = pendingPower;
        confirmTimer.stop();
        pendingPower = "";
        notchMode = "expanded";
        if (!canDo(kind))
            return;
        if (kind === "poweroff")
            backend.powerOff();
        else if (kind === "reboot")
            backend.reboot();
        else if (kind === "suspend")
            backend.suspend();
        focusField();
    }
    function cancelPower() {
        confirmTimer.stop();
        pendingPower = "";
        notchMode = "expanded";
        focusField();
    }
    function sanitize(text) {
        return String(text).replace(/[\u0000-\u001f\u007f]+/g, " ").trim().slice(0, 240);
    }
    function isPrintable(event) {
        if (event.text.length === 0)
            return false;
        const c = event.text.charCodeAt(0);
        return c >= 32 && c !== 127 && !(event.modifiers & (Qt.ControlModifier | Qt.AltModifier | Qt.MetaModifier));
    }
    /** Reinicia la cuenta de inactividad (actividad del usuario). */
    function poke() {
        if (idleTimer.running)
            idleTimer.restart();
    }

    Connections {
        target: root.backend
        ignoreUnknownSignals: true
        function onLoginFailed() {
            // SDDM 0.21 envía LoginFailed dos veces por intento fallido: la segunda no debe repetir nada.
            if (!root.attemptPending && root.authState === "failed")
                return;
            authTimer.stop();
            root.attemptPending = false;
            root.authState = "failed";
            root.wipe();
            // Si PAM explicó el motivo (cuenta bloqueada, caducada…), eso, no «contraseña incorrecta».
            root.showMessage(root.meaningfulInfo(root.attemptInfo) ? root.attemptInfo
                             : root.manualEntry ? "Incorrect user name or password" : "Incorrect password", "error");
            shake.restart();
            if (root.notchMode !== "expanded")
                root.notchMode = "expanded";
            root.focusField();
        }
        function onLoginSucceeded() {
            root.attemptPending = false;
            root.authState = "succeeded";
            root.wipe();
            root.clearMessage();
            authTimer.restart();
        }
        function onInformationMessage(message) {
            const text = root.sanitize(message);
            if (root.attemptPending && root.meaningfulInfo(text))
                root.attemptInfo = root.sanitize(root.attemptInfo === "" ? text : root.attemptInfo + " " + text);
            root.showMessage(text, "info");
        }
    }

    Timer {
        id: authTimer
        interval: st.authTimeout * 1000
        onTriggered: {
            if (root.authState === "authenticating") {
                // SDDM no contestó, pero el intento SIGUE abierto en él (no se puede cancelar desde el tema): no se dice
                // que haya terminado ni se invita a reintentar. Su respuesta, cuando llegue, se aplica (fase D.1).
                root.authState = "idle";
                root.showMessage("The login service hasn't answered yet. Your attempt is still pending.", "info");
                root.focusField();
            } else if (root.authState === "succeeded") {
                // SDDM debería haber cerrado el greeter; si sigue aquí, devolver el control.
                root.authState = "idle";
                root.focusField();
            }
        }
    }
    Timer {
        id: idleTimer
        interval: st.notchIdleCollapse * 1000
        running: st.notchIdleCollapse > 0 && root.loginUi && root.notchMode !== "compact" && !root.busy
        onTriggered: root.collapse()
    }
    Timer {
        id: confirmTimer
        interval: 30000
        onTriggered: if (root.notchMode === "confirm") root.cancelPower()
    }

    onNotchModeChanged: poke()

    // Teclado virtual: Qt sólo lo activa con un campo enfocado y tras `InputMethod.show()`. Al ocultarlo (botón,
    // Login Edge recogido, otra página) se le dice a Qt que lo esconda. Nada de esto se ejecuta si no está disponible.
    onKeyboardShownChanged: {
        if (keyboardShown) {
            if (!fieldHasFocus())
                focusField();
            InputMethod.show();
        } else if (keyboardAvailable && root.Window.active) {
            InputMethod.hide();
        }
    }
    onBusyChanged: {
        // Fin de la espera (fallo o tiempo agotado): el campo vuelve a ser editable y Qt necesita que se le pida otra vez.
        if (!busy && keyboardShown)
            Qt.callLater(() => {
                if (root.keyboardShown && root.fieldHasFocus())
                    InputMethod.show();
            });
    }
    function fieldHasFocus() {
        return passwordField.input.activeFocus || usernameField.input.activeFocus;
    }
    Connections {
        target: InputMethod
        enabled: root.keyboardShown
        function onVisibleChanged() {
            // Qt lo escondió con el foco aún en un campo editable: fue la tecla de ocultar del propio teclado, así que el
            // usuario lo cerró. Si el foco se fue a un botón, o el campo pasó a sólo lectura mientras SDDM responde, se
            // queda pedido y vuelve con el campo.
            if (!InputMethod.visible)
                Qt.callLater(() => {
                    if (root.keyboardShown && !InputMethod.visible && root.fieldHasFocus() && !root.busy)
                        root.keyboardRequested = false;
                });
        }
    }
    Connections {
        target: passwordField.input
        enabled: root.keyboardShown
        function onActiveFocusChanged() {
            if (passwordField.input.activeFocus)
                InputMethod.show();
        }
    }
    Connections {
        target: usernameField.input
        enabled: root.keyboardShown
        function onActiveFocusChanged() {
            if (usernameField.input.activeFocus)
                InputMethod.show();
        }
    }
    Connections {
        target: root.Window.window
        ignoreUnknownSignals: true
        function onActiveFocusItemChanged() {
            root.poke();
        }
        function onActiveChanged() {
            // Con multiMonitor=primary ninguna otra ventana tiene formulario: si pierde el teclado, lo recupera.
            if (root.Window.window && !root.Window.window.active && root.ownsKeyboard && st.multiMonitor === "primary")
                root.reclaimKeyboard();
        }
    }
    // Si otra ventana también se cree dueña del teclado, recuperarlo sin límite lo haría saltar entre las dos a cada
    // tecla y la contraseña quedaría repartida (2026-12-07, monitor apagado y encendido con `primary`). Tras unos
    // intentos seguidos se deja de insistir hasta que haya calma; pulsar o mover el ratón sigue funcionando.
    property int reclaims: 0
    function reclaimKeyboard() {
        if (reclaims >= 3) {
            if (reclaims === 3)
                console.info("sumi-sddm: keyboard reclaim paused (another view keeps taking it)");
            reclaims = 4;
            return;
        }
        reclaims++;
        reclaimCalm.restart();
        claimTimer.restart();
    }
    Timer {
        id: reclaimCalm
        interval: 3000
        onTriggered: root.reclaims = 0
    }

    // ── Teclado entre pantallas (fase D.1) ──────────────────────────────────────────────
    // SDDM crea una ventana por pantalla y, en X11 (sin gestor de ventanas), activa la que quiere: en la VM, la de la
    // pantalla secundaria, también la que aparece al conectar un monitor. Las teclas (físicas y del teclado virtual)
    // iban a esa ventana aunque se hubiera pulsado en otra, y con multiMonitor=primary no tiene formulario.
    /** Esta ventana debe recibir el teclado: la principal con el formulario, o la única pantalla. */
    readonly property bool ownsKeyboard: loginUi && (primary || screenCount <= 1)
    function activateWindow() {
        const w = root.Window.window;
        if (w && !w.active && !wayland)
            w.requestActivate();
    }
    onScreenCountChanged: { claimTimer.restart(); screenStateChanged(); }
    onOwnsKeyboardChanged: { claimTimer.restart(); screenStateChanged(); }

    // Diagnóstico de pantallas: cada vista registra su estado cuando cambia (sólo nombres de salida y recuentos).
    readonly property string screenName: Screen.name
    function logScreen() {
        console.info("sumi-sddm: view screen=" + (screenName || "?") + " screens=" + screenCount + " primary=" + primary
                     + " form=" + loginUi + " keyboard=" + ownsKeyboard);
    }
    function screenStateChanged() {
        if (ready)
            Qt.callLater(logScreen);
    }
    onScreenNameChanged: screenStateChanged()
    onPrimaryChanged: screenStateChanged()
    onLoginUiChanged: screenStateChanged()
    Timer {
        id: claimTimer
        // Después de que SDDM active la suya (también tras conectar una pantalla).
        interval: 250
        onTriggered: if (root.ready && root.ownsKeyboard) root.activateWindow()
    }

    // Teclas que nadie más consumió. Compacta: escribir o Intro la expanden.
    Keys.onPressed: event => {
        if (!root.loginUi || root.notchMode !== "compact")
            return;
        if (event.key === Qt.Key_Return || event.key === Qt.Key_Enter || event.key === Qt.Key_Space || event.key === Qt.Key_Down) {
            root.expand();
            event.accepted = true;
        } else if (root.isPrintable(event)) {
            root.expand();
            const f = root.primaryField();
            if (f.insert)
                f.insert(f.cursorPosition, event.text);
            event.accepted = true;
        }
    }

    // ── Fondo ───────────────────────────────────────────────────────────────────────────
    Background {
        id: bg
        anchors.fill: parent
        style: st
    }

    TapHandler {
        onTapped: {
            if (root.notchMode === "compact")
                root.expand();
            else if (root.notchMode === "expanded")
                root.focusField();
        }
    }
    HoverHandler {
        // Sólo el movimiento real cuenta como actividad: Qt repite eventos del puntero quieto cada vez que cambia la
        // escena (el reloj, las ondas), y una contraseña a medias no se borraría nunca.
        property point last: Qt.point(-1, -1)
        onPointChanged: {
            const p = point.position;
            if (p.x !== last.x || p.y !== last.y)
                root.poke();
            last = Qt.point(p.x, p.y);
        }
    }

    // ── Reloj ───────────────────────────────────────────────────────────────────────────
    Clock {
        id: clock
        objectName: "clock"
        style: st
        readonly property real margin: st.px(56)
        readonly property bool atLeft: st.clockPosition.endsWith("left")
        readonly property bool atRight: st.clockPosition.endsWith("right")
        // Hueco bajo Login Edge: el de siempre, o lo que suben sus ondas más altas.
        readonly property real clearance: st.waves ? Math.max(40, 8 + 26 * st.waveSize) : 40
        width: Math.min(root.width - 2 * margin, st.px(900) * st.clockScale)
        align: atLeft ? Text.AlignLeft : atRight ? Text.AlignRight : Text.AlignHCenter
        x: (atLeft ? margin : atRight ? root.width - width - margin : (root.width - width) / 2) + st.px(st.clockOffsetX)
        // Nunca por debajo del borde: con una escala alta en una pantalla pequeña, Login Edge desplegado empujaría el
        // reloj fuera (fase D, D4). Con el teclado virtual abierto, tampoco por debajo de él ni de la tira de usuarios.
        readonly property real floor: !root.keyboardShown ? root.height
                                      : (strip.visible ? root.stripTop : root.keyboardTop) - st.px(16)
        y: Math.min(floor - implicitHeight,
                    (st.clockPosition === "center"
                     ? Math.max(root.height * 0.2, (notch.visible ? notch.height : 0) + st.px(clearance))
                     : st.clockPosition.startsWith("top") ? margin : root.height - implicitHeight - margin)
                    + st.px(st.clockOffsetY))
        // Si así queda encima de Login Edge (pantallas bajas), se oculta mientras el teclado está abierto.
        readonly property bool underNotch: x < notch.x + notch.width && x + width > notch.x
        visible: !root.keyboardShown || !underNotch || y >= root.formBottom + st.px(8)
        Behavior on y {
            NumberAnimation {
                duration: st.dur(460)
                easing.type: Easing.BezierSpline
                easing.bezierCurve: st.curve
            }
        }
    }

    // ── Usuarios ────────────────────────────────────────────────────────────────────────
    UserStrip {
        id: strip
        objectName: "userStrip"
        style: st
        // Con el teclado virtual abierto va encima de él; si no cabe bajo Login Edge, se oculta hasta cerrarlo.
        visible: root.loginUi && st.userStrip !== "never"
                 && (root.listedCount > 1 || (root.listedCount === 1 && (st.userStrip === "always" || showOther)))
                 && (!root.keyboardShown || root.stripTop >= root.formBottom + st.px(8))
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: parent.bottom
        anchors.bottomMargin: st.px(st.userStripMargin) + (root.height - root.keyboardTop)
        width: root.width - st.px(64)
        model: root.users
        listed: root.listedUsers
        count: root.userCount
        currentIndex: root.userIndex
        manualEntry: root.manualEntry
        showOther: root.listedCount > 0 && root.manualAllowed
        locked: root.busy || root.attemptPending
        onSelected: (index, fromKeyboard) => root.selectUser(index, fromKeyboard)
        onActivated: root.expand()
        onTyped: text => {
            root.expand();
            const f = root.primaryField();
            if (f.insert)
                f.insert(f.cursorPosition, text);
        }
    }

    KeyboardLayouts {
        id: kbLayouts
        keyboard: root.keyboardState
        wayland: root.wayland
    }
    readonly property alias layouts: kbLayouts

    // ── Notch ───────────────────────────────────────────────────────────────────────────
    Notch {
        id: notch
        objectName: "notch"
        style: st
        visible: root.loginUi
        anchors.horizontalCenter: parent.horizontalCenter
        y: 0

        readonly property real pad: st.px(18)
        // Nunca más ancho que la pantalla (con sus hombros y un margen): con uiScale y anchuras altas en una pantalla
        // estrecha o vertical, los bordes del campo y los botones de energía quedarían fuera (fase D, L8/D4).
        readonly property real maxBodyWidth: Math.max(st.px(120), root.width - 2 * shoulder - 2 * st.px(8))
        readonly property real contentWidth: Math.min(st.px(st.notchExpandedWidth), maxBodyWidth) - 2 * pad
        readonly property Item activePage: root.notchMode === "sessions" ? sessionsPage
                                         : root.notchMode === "confirm" ? confirmPage
                                         : root.notchMode === "expanded" ? loginPage : null

        // Las ondas acompañan: se avivan al escribir o cambiar de página, corren mientras SDDM responde y un fallo las tiñe.
        waves.tint: st.waveReact && root.messageKind === "error" ? st.error : st.waveColor
        waves.hurry: st.waveReact && root.authState === "authenticating"
        onActivePageChanged: waves.agitate()

        bodyWidth: Math.min(maxBodyWidth, root.notchMode === "compact" ? st.px(st.notchCompactWidth)
                                                                      : st.px(st.notchExpandedWidth))
        bodyHeight: activePage ? activePage.implicitHeight + st.px(16) + st.px(18) : st.px(st.notchCompactHeight)

        MouseArea {
            anchors.fill: parent
            enabled: root.notchMode === "compact"
            cursorShape: Qt.PointingHandCursor
            onClicked: root.expand()
        }

        component Page: FocusScope {
            property bool active: false
            x: (notch.body.width - width) / 2
            y: st.px(16)
            width: notch.contentWidth
            opacity: active ? 1 : 0
            visible: active || opacity > 0
            enabled: active
            Behavior on opacity {
                NumberAnimation {
                    duration: st.dur(220)
                    easing.type: Easing.OutCubic
                }
            }
        }

        // Compacta: candado y nombre.
        Item {
            objectName: "compactPage"
            anchors.fill: parent
            opacity: root.notchMode === "compact" ? 1 : 0
            visible: opacity > 0
            Behavior on opacity {
                NumberAnimation {
                    duration: st.dur(180)
                }
            }
            Row {
                anchors.centerIn: parent
                anchors.verticalCenterOffset: -st.px(1)
                spacing: st.px(7)
                Icon {
                    name: "lock"
                    size: st.px(13)
                    stroke: 2
                    color: st.textDim
                    anchors.verticalCenter: parent.verticalCenter
                }
                Text {
                    text: root.manualEntry ? "Log in" : root.displayName
                    width: Math.min(implicitWidth, notch.bodyWidth - st.px(56))
                    elide: Text.ElideRight
                    color: st.textDim
                    font.family: st.fontFamily
                    font.pixelSize: st.fs(12.5)
                    font.weight: Font.Medium
                    anchors.verticalCenter: parent.verticalCenter
                }
            }
        }

        // Expandida: autenticación.
        Page {
            id: loginPage
            objectName: "loginPage"
            active: root.notchMode === "expanded"
            implicitHeight: loginColumn.implicitHeight

            Column {
                id: loginColumn
                width: parent.width
                spacing: st.px(12)

                // Nombre y, si es distinto, el de la cuenta.
                Item {
                    width: parent.width
                    height: nameLabel.implicitHeight
                    Text {
                        id: nameLabel
                        width: Math.min(implicitWidth, parent.width)
                        text: root.manualEntry ? "Log in" : root.displayName
                        elide: Text.ElideRight
                        color: st.text
                        font.family: st.fontFamily
                        font.pixelSize: st.fs(16)
                        font.weight: Font.DemiBold
                    }
                    Text {
                        anchors.left: nameLabel.right
                        anchors.leftMargin: st.px(12)
                        anchors.right: parent.right
                        anchors.baseline: nameLabel.baseline
                        horizontalAlignment: Text.AlignRight
                        visible: text !== root.displayName && width > st.px(40)
                        text: root.manualEntry ? "" : root.currentLogin
                        elide: Text.ElideRight
                        color: st.textDim
                        font.family: st.fontFamily
                        font.pixelSize: st.fs(12.5)
                    }
                }

                InputField {
                    id: usernameField
                    objectName: "usernameField"
                    virtualKeyboardDock: keyboardDock
                    style: st
                    width: parent.width
                    visible: root.manualEntry
                    icon: "user"
                    placeholder: "User name"
                    readOnly: root.busy
                    onAccepted: passwordField.input.forceActiveFocus()
                    onEscaped: {
                        if (text.length > 0)
                            wipe();
                        else
                            root.collapse();
                    }
                    input.onTextChanged: {
                        root.poke();
                        notch.waves.agitate();
                        if (root.messageKind !== "" && !root.busy)
                            root.clearMessage();
                    }
                }

                InputField {
                    id: passwordField
                    objectName: "passwordField"
                    virtualKeyboardDock: keyboardDock
                    style: st
                    width: parent.width
                    visible: root.needsPassword
                    secret: true
                    icon: "lock"
                    placeholder: "Password"
                    readOnly: root.busy
                    onAccepted: root.submit()
                    onEscaped: {
                        if (text.length > 0)
                            root.wipe();
                        else
                            root.collapse();
                    }
                    input.onTextChanged: {
                        root.poke();
                        notch.waves.agitate();
                        if (text.length > 0 && !root.busy) {
                            if (root.authState === "failed")
                                root.authState = "idle";
                            if (root.messageKind !== "")
                                root.clearMessage();
                        }
                    }
                    transform: Translate {
                        id: shakeOffset
                    }

                    Icon {
                        objectName: "capsIndicator"
                        visible: root.capsLock
                        name: "caps"
                        size: st.px(16)
                        color: st.textDim
                        anchors.verticalCenter: parent.verticalCenter
                        Accessible.role: Accessible.StaticText
                        Accessible.name: "Caps Lock is on"
                    }
                    IconButton {
                        id: submitButton
                        objectName: "submitButton"
                        style: st
                        size: st.px(32)
                        icon: root.authState === "succeeded" ? "check" : "arrow-right"
                        label: "Log in"
                        busy: root.authState === "authenticating"
                        readonly property bool armed: passwordField.text.length > 0 || root.busy
                        fill: armed ? st.accent : st.fieldHover
                        tint: armed ? st.inkOnFill : st.textDim
                        activeFocusOnTab: false
                        onClicked: root.submit()
                    }
                }

                PillButton {
                    id: loginButton
                    objectName: "loginButton"
                    style: st
                    visible: !root.needsPassword
                    width: parent.width
                    height: st.px(40)
                    maxWidth: parent.width
                    kind: "primary"
                    text: root.authState === "authenticating" ? "Logging in…" : "Log In"
                    onClicked: root.submit()
                    Keys.onEscapePressed: root.collapse()
                }

                Row {
                    id: messageRow
                    objectName: "messageRow"
                    visible: root.message !== ""
                    width: parent.width
                    spacing: st.px(8)
                    Icon {
                        visible: root.messageKind === "error"
                        name: "alert"
                        size: st.px(15)
                        color: st.error
                        anchors.verticalCenter: parent.verticalCenter
                    }
                    Text {
                        width: parent.width - (root.messageKind === "error" ? st.px(23) : 0)
                        text: root.message
                        color: root.messageKind === "error" ? st.error : st.textDim
                        wrapMode: Text.Wrap
                        maximumLineCount: 2
                        elide: Text.ElideRight
                        font.family: st.fontFamily
                        font.pixelSize: st.fs(13)
                        Accessible.role: Accessible.AlertMessage
                        Accessible.name: root.message
                    }
                }

                Text {
                    objectName: "layoutHint"
                    visible: kbLayouts.several && kbLayouts.chord !== ""
                    width: parent.width
                    text: kbLayouts.chord + " switches the keyboard layout"
                    elide: Text.ElideRight
                    color: st.textDim
                    font.family: st.fontFamily
                    font.pixelSize: st.fs(12.5)
                }

                Item {
                    id: formFooter
                    width: parent.width
                    height: st.px(32)

                    PillButton {
                        id: sessionButton
                        objectName: "sessionButton"
                        style: st
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        icon: "monitor"
                        chevron: true
                        text: root.sessionCount > 0 ? root.sessionName : "No sessions"
                        maxWidth: parent.width - sideControls.width - st.px(16)
                        minWidth: st.px(80)
                        enabled: root.sessionCount > 0 && !root.busy && !root.attemptPending
                        onClicked: root.openSessions()
                        Accessible.name: "Session: " + text
                    }

                    Row {
                        id: sideControls
                        anchors.right: parent.right
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: st.px(8)

                        // Distribuciones; en X11 se sabe cuál está activa y las demás se atenúan.
                        Text {
                            objectName: "layoutLabel"
                            visible: kbLayouts.several && formFooter.width >= st.px(380)
                            anchors.verticalCenter: parent.verticalCenter
                            rightPadding: st.px(4)
                            textFormat: Text.StyledText
                            text: kbLayouts.codes.map((c, i) => kbLayouts.current < 0 || i === kbLayouts.current
                                                                ? c : "<font color=\"" + st.textFaint + "\">" + c + "</font>").join(" · ")
                            color: st.textDim
                            font.family: st.fontFamily
                            font.pixelSize: st.fs(11.5)
                            font.weight: Font.DemiBold
                            font.letterSpacing: st.px(0.8)
                            Accessible.role: Accessible.StaticText
                            Accessible.name: "Keyboard layouts: " + kbLayouts.codes.join(", ")
                        }

                        // Teclado virtual: sólo si es utilizable aquí (módulo presente y InputMethod=qtvirtualkeyboard).
                        IconButton {
                            objectName: "keyboardButton"
                            style: st
                            size: st.px(32)
                            visible: root.keyboardAvailable && root.keyboardFits && root.keyboardUseful
                            icon: "keyboard"
                            label: root.keyboardShown ? "Hide on-screen keyboard" : "Show on-screen keyboard"
                            fill: root.keyboardShown ? st.accent : st.field
                            tint: root.keyboardShown ? st.inkOnFill : st.text
                            onClicked: root.toggleKeyboard()
                        }

                        component PowerButton: IconButton {
                            required property string action
                            style: st
                            size: st.px(32)
                            visible: root.canDo(action)
                            enabled: !root.busy
                            onClicked: root.requestPower(action)
                        }
                        PowerButton {
                            objectName: "suspendButton"
                            action: "suspend"
                            icon: "moon"
                            label: "Sleep"
                        }
                        PowerButton {
                            objectName: "rebootButton"
                            action: "reboot"
                            icon: "restart"
                            label: "Restart"
                        }
                        PowerButton {
                            objectName: "poweroffButton"
                            action: "poweroff"
                            icon: "power"
                            label: "Shut Down"
                        }
                    }
                }
            }
        }

        // Selector de sesión.
        Page {
            id: sessionsPage
            objectName: "sessionsPage"
            active: root.notchMode === "sessions"
            implicitHeight: sessionsColumn.implicitHeight
            Keys.onEscapePressed: root.chooseSession(root.sessionIndex)

            Column {
                id: sessionsColumn
                width: parent.width
                spacing: st.px(10)

                Item {
                    width: parent.width
                    height: st.px(28)
                    IconButton {
                        style: st
                        size: st.px(28)
                        icon: "back"
                        label: "Back"
                        anchors.left: parent.left
                        anchors.verticalCenter: parent.verticalCenter
                        activeFocusOnTab: false
                        onClicked: root.chooseSession(root.sessionIndex)
                    }
                    Text {
                        anchors.centerIn: parent
                        text: "Session"
                        color: st.text
                        font.family: st.fontFamily
                        font.pixelSize: st.fs(15)
                        font.weight: Font.DemiBold
                    }
                }

                ListView {
                    id: sessionView
                    objectName: "sessionView"
                    width: parent.width
                    readonly property real rowHeight: st.px(38)
                    height: Math.min(count, 5) * rowHeight
                    clip: true
                    model: root.sessions
                    keyNavigationEnabled: true
                    keyNavigationWraps: false
                    boundsBehavior: Flickable.StopAtBounds
                    highlightMoveDuration: st.dur(120)
                    Keys.onReturnPressed: root.chooseSession(currentIndex)
                    Keys.onEnterPressed: root.chooseSession(currentIndex)
                    Keys.onSpacePressed: root.chooseSession(currentIndex)
                    Accessible.role: Accessible.List
                    Accessible.name: "Sessions"

                    highlight: Rectangle {
                        radius: st.plateRadius
                        color: st.text
                    }

                    delegate: Item {
                        id: srow
                        required property int index
                        required property var model
                        readonly property color ink: ListView.isCurrentItem ? st.inkOnFill : st.text
                        width: sessionView.width
                        height: sessionView.rowHeight
                        Text {
                            anchors.left: parent.left
                            anchors.leftMargin: st.px(14)
                            anchors.right: check.left
                            anchors.rightMargin: st.px(8)
                            anchors.verticalCenter: parent.verticalCenter
                            text: srow.model.name ?? ""
                            elide: Text.ElideRight
                            color: srow.ink
                            font.family: st.fontFamily
                            font.pixelSize: st.fs(14)
                            font.weight: srow.index === root.sessionIndex ? Font.DemiBold : Font.Normal
                        }
                        Icon {
                            id: check
                            anchors.right: parent.right
                            anchors.rightMargin: st.px(12)
                            anchors.verticalCenter: parent.verticalCenter
                            visible: srow.index === root.sessionIndex
                            name: "check"
                            size: st.px(16)
                            color: srow.ink
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.chooseSession(srow.index)
                        }
                        Accessible.role: Accessible.ListItem
                        Accessible.name: srow.model.name ?? ""
                        Accessible.selected: srow.index === root.sessionIndex
                    }
                }
            }
        }

        // Confirmación de energía.
        Page {
            id: confirmPage
            objectName: "confirmPage"
            active: root.notchMode === "confirm"
            implicitHeight: confirmColumn.implicitHeight
            Keys.onEscapePressed: root.cancelPower()

            readonly property var copy: ({
                    "poweroff": ["power", "Shut down now?", "The computer will turn off.", "Shut Down"],
                    "reboot": ["restart", "Restart now?", "The computer will restart.", "Restart"],
                    "suspend": ["moon", "Sleep now?", "The computer will go to sleep.", "Sleep"]
                })
            readonly property var c: copy[root.pendingPower] || copy["poweroff"]

            Column {
                id: confirmColumn
                width: parent.width
                spacing: st.px(12)

                Row {
                    spacing: st.px(12)
                    Rectangle {
                        width: st.px(40)
                        height: width
                        radius: st.plateRadius
                        color: st.field
                        border.width: Math.max(1, st.px(1))
                        border.color: st.line
                        anchors.verticalCenter: parent.verticalCenter
                        Icon {
                            anchors.centerIn: parent
                            name: confirmPage.c[0]
                            size: st.px(19)
                            color: st.text
                        }
                    }
                    Column {
                        width: confirmColumn.width - st.px(52)
                        spacing: st.px(2)
                        anchors.verticalCenter: parent.verticalCenter
                        Text {
                            width: parent.width
                            text: confirmPage.c[1]
                            elide: Text.ElideRight
                            color: st.text
                            font.family: st.fontFamily
                            font.pixelSize: st.fs(16)
                            font.weight: Font.DemiBold
                        }
                        Text {
                            width: parent.width
                            text: confirmPage.c[2]
                            elide: Text.ElideRight
                            color: st.textDim
                            font.family: st.fontFamily
                            font.pixelSize: st.fs(13)
                        }
                    }
                }
                Row {
                    id: confirmButtons
                    spacing: st.px(8)
                    readonly property real each: (confirmColumn.width - spacing) / 2
                    PillButton {
                        id: cancelButton
                        objectName: "cancelButton"
                        style: st
                        text: "Cancel"
                        width: confirmButtons.each
                        height: st.px(38)
                        onClicked: root.cancelPower()
                        KeyNavigation.right: confirmButton
                        KeyNavigation.tab: confirmButton
                    }
                    PillButton {
                        id: confirmButton
                        objectName: "confirmButton"
                        style: st
                        kind: "danger"
                        text: confirmPage.c[3]
                        width: confirmButtons.each
                        height: st.px(38)
                        onClicked: root.confirmPower()
                        KeyNavigation.left: cancelButton
                        KeyNavigation.tab: cancelButton
                    }
                }
            }
        }
    }

    // Pulsar en una pantalla con formulario le da el teclado (sin quitarle el clic a nadie: PointHandler sólo observa).
    // Llevar el puntero a ella también (2026-12-07, con dos monitores reales): sin gestor de ventanas en X11, quien
    // movía el ratón a otra pantalla seguía escribiendo en la anterior. Cuenta el movimiento real del puntero, no su
    // mera presencia: al arrancar X lo deja en una pantalla cualquiera, y Qt repite eventos de hover sin movimiento
    // cuando la escena cambia. Así, quien escribe sin tocar el ratón sigue en la principal.
    Item {
        anchors.fill: parent
        z: 1000
        PointHandler {
            onActiveChanged: if (active && root.loginUi) root.activateWindow()
        }
        HoverHandler {
            id: pointerFocus
            objectName: "pointerFocus"
            enabled: root.loginUi
            property point last: Qt.point(-1, -1)
            onPointChanged: {
                const p = point.position;
                if (hovered && last.x >= 0 && (p.x !== last.x || p.y !== last.y))
                    root.activateWindow();
                last = p;
            }
            onHoveredChanged: if (!hovered) last = Qt.point(-1, -1)
        }
    }
    Pointer {
        z: 2000
        style: st
        active: root.wayland
    }

    /** El teclado sigue al puntero en esta pantalla (sólo si tiene formulario). */
    readonly property bool keyboardFollowsPointer: pointerFocus.enabled

    // ── Teclado virtual ─────────────────────────────────────────────────────────────────
    // Cada vista reserva su propio espacio. El único panel de Qt se mueve al espacio del campo enfocado.
    Item {
        id: keyboardDock
        objectName: "keyboardDock"
        z: 10
        property Item panel: null
        readonly property bool panelRequested: visible && root.Window.active
        width: root.keyboardWidth
        height: panel ? panel.implicitHeight : 0
        x: (root.width - width) / 2
        y: root.keyboardShown ? root.height - height : root.height
        visible: root.keyboardShown || y < root.height - 0.5
        onPanelChanged: Qt.callLater(measure)
        onHeightChanged: Qt.callLater(measure)
        function measure() {
            // Fuera del enlace y diferido: el alto sale del ancho, y medir dentro de la misma pasada cerraría el ciclo.
            if (!panel || panel.width <= 0 || panel.implicitHeight <= 0)
                return;
            const a = panel.width / panel.implicitHeight;
            if (Math.abs(a - root.keyboardAspect) > 0.01 * root.keyboardAspect)
                root.keyboardAspect = a;
        }
        Behavior on y {
            NumberAnimation {
                duration: st.dur(260)
                easing.type: Easing.OutCubic
            }
        }
    }
    // Se carga antes de enfocar un campo para evitar que Qt cree una ventana de teclado aparte.
    Loader {
        id: keyboardLoader
        active: false
        sourceComponent: root.keyboardComponent
        readonly property Item panel: item as Item
        // qmllint disable missing-property
        readonly property Item dock: panel?.focusDock ?? keyboardDock
        // qmllint enable missing-property
        parent: dock
        width: dock.width
        height: dock.height
        Binding {
            target: keyboardLoader.dock
            property: "panel"
            value: keyboardLoader.panel
            when: keyboardLoader.panel !== null
        }
        Binding {
            target: keyboardLoader.panel
            property: "requested"
            // qmllint disable missing-property
            value: keyboardLoader.dock.panelRequested
            // qmllint enable missing-property
            when: keyboardLoader.panel !== null
        }
    }

    SequentialAnimation {
        id: shake
        running: false
        alwaysRunToEnd: false
        NumberAnimation { target: shakeOffset; property: "x"; to: st.animate ? -st.px(10) : 0; duration: st.dur(50) }
        NumberAnimation { target: shakeOffset; property: "x"; to: st.animate ? st.px(9) : 0; duration: st.dur(70) }
        NumberAnimation { target: shakeOffset; property: "x"; to: st.animate ? -st.px(6) : 0; duration: st.dur(70) }
        NumberAnimation { target: shakeOffset; property: "x"; to: st.animate ? st.px(3) : 0; duration: st.dur(60) }
        NumberAnimation { target: shakeOffset; property: "x"; to: 0; duration: st.dur(50) }
    }
}
