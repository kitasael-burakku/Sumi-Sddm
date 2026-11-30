# Sumi-SDDM — Fase D: estabilidad del greeter y de la interfaz gráfica

| | |
|---|---|
| Fechas | 2026-11-29 (plan) · 2026-11-30 (ejecución) |
| Base | commit local `b5a3809` (bloques 1–1.3 consolidados sobre 0.6.5; sin tag ni push) |
| Paquete experimental | `0.6.5-0.3` (`TEST-BUILD`: base `b5a3809`, diff `a655c09e4f16aa90`) |
| Entorno | VM libvirt `archlinux` (CachyOS, SDDM 0.21.0-8, Qt 6.12.1, Plasma 6.8.3, `virtio-vga` de una sola salida, ext4) desde `post-block1.3` |
| Restricciones respetadas | Nada instalado en el anfitrión ni en su SDDM; Sumi Shell sin tocar; identidad Black Frost sin cambios; `VERSION` sin cambios; sin fases E/F; sin push ni AUR; sin dependencias nuevas; acceso remoto de la VM igual (clave de sesión rotada, ver §9) |

Leyenda: **Confirmado** (reproducido) · **Corregido** · **Descartado** · **Pendiente** · **Propuesta** (necesita aprobación).

---

## 1. Resumen

| # | Hallazgo | Severidad | Estado |
|---|---|---|---|
| D1-1 | **M3**: el avatar roto de cualquier usuario local hacía fallar la prueba previa y bloqueaba `apply/activate/rollback` (9 de 12 casos) | Medium | Confirmado en la VM · **corregido** · verificado en la VM |
| D1-2 | Un `~/.face.icon` que es un **FIFO** bloquea el único hilo de carga de imágenes del greeter: ni wallpaper ni avatares de nadie | Medium | Confirmado en pantalla real · **corregido** (política «sólo directorios de root», decisión del autor) · verificado |
| D1-3 | Tras un **cambio de resolución en caliente**, el avatar quedaba como un anillo vacío (rama `MultiEffect`) | Low (anterior a la fase) | Confirmado (X11, `xrandr`) · **corregido** · verificado |
| D2-1 | Greeter **X11** con `InputMethod=qtvirtualkeyboard` (configuración de SDDM de CachyOS): el teclado virtual de Qt aparece al enfocar la contraseña y tapa la mitad inferior | Low | Confirmado · **propuesta** (§7) |
| D3-1 | **L7**: tras el timeout, el formulario reenviaba un `login` que SDDM 0.21 descarta en silencio («Existing authentication ongoing, aborting») | Low | Confirmado en el binario de SDDM · **corregido** (pruebas QML) |
| D3-2 | El motivo de PAM (p. ej. cuenta bloqueada por faillock) quedaba tapado por «Incorrect password» | Medium | **Corregido** · verificado con faillock real |
| D3-3 | Respuesta tardía (`loginFailed`/`loginSucceeded` tras el timeout) | Low | **Corregido** (pruebas QML) |
| D4-1 | **L8**: con `multiMonitor=primary`, una sola pantalla sin marcar como principal → sin formulario | Low | **Corregido** (pruebas QML) |
| D4-2 | Con valores extremos permitidos (`uiScale=2`, `notchExpandedWidth=720`), Login Edge se salía en pantallas estrechas o verticales | Low | Confirmado (barrido) · **corregido** |
| D4-3 | Mismo caso en 640×480: el reloj quedaba 20 px por debajo del borde | Low | Confirmado (OpenGL) · **corregido** |
| D5-1 | `ResourceWarning: 35 uncollectable objects` | Informational | **Descartado como fallo de Sumi**: es PySide6 6.12 + Python 3.14 (una sola `Property` deja 1 objeto al cerrar) |
| D5-2 | Memoria, procesos y temporizadores del editor | — | **Descartado**: sin crecimiento sostenido ni fugas (2000 ciclos) |

Pruebas: **Python 261 → 266**, **QML 57 → 65**, ambas suites en verde (QML con el renderizador software **y** con OpenGL); `gen --check`
OK; `qmllint` sin avisos en el tema y el arnés.

---

## 2. D1 — Avatares y usuarios

### 2.1 M3 (D1-1) — reproducción y corrección

Método: la prueba previa **real** del helper (`sumi-sddm system probe`: el greeter de SDDM como `sddm`, offscreen) con
distintos avatares del segundo usuario (`prueba`), primero con `0.6.5-0.2` y después con `0.6.5-0.3`.

| Caso | 0.6.5-0.2 | 0.6.5-0.3 |
|---|---|---|
| S1 `.face.icon` legible (home 0755) | OK | OK, `avatarWarnings: 0` |
| S2 `.face.icon` 0600, home 0755 | **falla**: `Avatar.qml:66:5: QML Image: Cannot open` | OK, `avatarWarnings: 1` |
| S3 `.face.icon` 0600, home 0711 | **falla** | OK, 1 |
| S4 imagen corrupta | **falla**: `Error decoding … Unable to read image data` | OK, 1 |
| S5 imagen de 16000×16000 | **falla** (límite de memoria de Qt) | OK, 1 |
| S6 `.face.icon` es un directorio | **falla** | OK, 1 |
| S7 `.face.icon` es un FIFO | OK (**sin aviso**: ver D1-2) | OK |
| S8 enlace a `/etc/shadow` | **falla** | OK, 1 |
| S9 icono de AccountsService ilegible (sin home) | **falla** | OK, 1 |
| S10 icono de AccountsService corrupto | **falla** | OK, 1 |
| S11 icono de AccountsService enorme | **falla** | OK, 1 |
| S12 sin avatar, sin home | OK | OK, 0 |
| `apply` y `rollback` con el avatar roto | bloqueados | **funcionan** |

**Corrección:** `tools/sumiconf/probe.py`. Los fallos de carga de imagen que vienen de `Avatar.qml` («Cannot open» /
«Error decoding») ya no cuentan como problema: el greeter enseña las iniciales. Se cuentan en `avatarWarnings`, **sin
rutas ni nombres** (la ruta revelaría de quién es cada avatar). El resto sigue siendo fatal: avisos QML, `TypeError`,
módulos ausentes, el wallpaper que no carga y la falta de `ready`. `system log` usa el mismo juicio (en texto: «N
avatar(es) no se pudieron cargar: se ven las iniciales»).

### 2.2 FIFO como avatar (D1-2)

- **Arnés (anfitrión, offscreen):** con un FIFO como avatar del primer usuario, el wallpaper de control nunca se cargó
  (fondo de tinta en vez del rojo de control) y la captura no terminó en 60 s.
- **VM, pantalla real:** con `/home/prueba/.face.icon` como FIFO, el greeter no muestra el wallpaper y `sddm-editor`
  enseña «S» en lugar de su avatar (capturas del autor, 09:30). En el greeter real, el hilo `QQuickPixmapReader` estaba
  detenido en `wait_for_partner` (abriendo el FIFO). Sin el FIFO (reinicio de SDDM): wallpaper y avatar (captura de
  libvirt).
- El greeter sale al instante tras SIGTERM, y **el inicio de sesión funcionó** con el FIFO presente (09:29:31, sesión
  Plasma Wayland): la autenticación no se ve afectada.
- Afecta a cualquier tema de SDDM que cargue avatares con `Image` de QML: SDDM ofrece `~/.face.icon` si `stat` lo ve.

**Corrección** (opción «sólo directorios de root», elegida por el autor):
- `theme/sumi/components/Avatar.qml`: sólo se cargan imágenes de `trustedDirs` (`/var/lib/AccountsService/icons/` y
  `/usr/share/`, donde está FacesDir). Se rechazan `..`, `./` y `//`. Si SDDM da otra ruta (p. ej. `~/.face.icon`), se
  prueba el icono de AccountsService del usuario (nombre validado con `^[a-z_][a-z0-9_.-]{0,31}$`) y, si no hay, las
  iniciales.
- `theme/sumi/components/UserStrip.qml`: pasa el nombre de usuario al avatar.
- `tools/sumiconf/avatar.py`: `avatar info` → `sddmUses` sólo puede ser el icono de AccountsService (lo que de verdad
  verá el tema). `faceIcon` sigue informando.
- `README.md` y la documentación del módulo: el avatar es el de AccountsService; `~/.face.icon` no se usa.
- **Verificado en la VM** con el FIFO presente: wallpaper y avatar naranja visibles; 0 hilos en `wait_for_partner`.
- Coste: quien use `~/.face.icon` con un `$HOME` legible por otros pierde ese avatar en Sumi (en Arch y CachyOS los
  `$HOME` son 0700, así que no funcionaba). `sumi-sddm avatar set` y Sumi Settings ya usan AccountsService.

### 2.3 Avatar tras un cambio de resolución (D1-3)

En la VM (greeter X11), tras `xrandr --mode 1280x1024` el avatar quedaba como un anillo vacío, de forma reproducible.
Al cambiar de tamaño, la imagen se vuelve a decodificar (`sourceSize` nuevo): `layer.enabled` dependía del estado de
carga, se apagaba y encendía, y el `MultiEffect` se quedaba sin contenido.

- Prueba nueva `tst_avatar.test_round_image_survives_a_size_change`: **fallaba con OpenGL** (centro rojo) y pasaba con
  software (rama `Canvas`).
- Corrección: la capa depende sólo de que haya imagen (`!genericFace`), no del estado de carga.
- **Verificado en la VM**: avatar visible en 1280×1024, 1920×1080, 640×480 y 2560×1080 tras cada cambio en caliente.

### 2.4 Resto de D1

| Caso | Resultado |
|---|---|
| Usuario sin avatar | Iniciales con color estable (S12; capturas) |
| Directorio personal inaccesible | `sddmeditor` (home 0700) y `prueba` sin home: iniciales o icono de AccountsService, sin avisos que bloqueen |
| Cambio de avatar entre sesiones | `sumi-sddm avatar set` (AccountsService) → en el siguiente arranque del greeter, avatar naranja (capturas B/C/D) |
| Permisos de `$HOME` | No se modificó ningún `$HOME` real como corrección; `/home/prueba` se creó y se borró sólo como montaje de prueba |

---

## 3. D2 — X11 y Wayland

Se distingue el **servidor gráfico del greeter** (`[General] DisplayServer` de SDDM) del **tipo de sesión** elegida.
Plasma 6.8 ya no trae sesión X11 (`plasma-x11-session` no existe en los repositorios), así que, para tener una sesión
X11 real, se instaló `openbox` (repositorio oficial) en la VM. Greeter X11 mediante el `drop-in`
`/etc/sddm.conf.d/zz-sumi-phase-d-x11.conf` (ya retirado).

| Greeter | Sesión elegida | Tipo (systemd-logind) | Autenticación | Greeter al volver | Evidencia |
|---|---|---|---|---|---|
| Wayland (`kwin_wayland`, `QT_QPA_PLATFORM=wayland`) | Plasma (Wayland) | `wayland` | correcta | Sumi OK | bloques 1.2/1.3 y ronda A de hoy |
| Wayland | Openbox (X11) | `x11` (sesión 39) | correcta | Sumi OK | ronda B3, journal 10:06:31 |
| X11 (`Xorg`, `QT_QPA_PLATFORM=xcb`) | Openbox (X11) | `x11` (sesión 32) | correcta | Sumi OK | ronda B, journal 10:03:52 |
| X11 | Plasma (Wayland) | `wayland` (sesión 35) | correcta | Sumi OK, `sessions=2` | ronda B, journal 10:04:43 |

En los dos greeters: wallpaper, avatar, reloj, Login Edge, selector de sesiones (Plasma Wayland y Openbox), teclado
(Intro y Esc enviados también con `virsh send-key`), Bloq Mayús y Tab/Shift-Tab, según el autor. `system log`: «Sumi: OK»
en cada arranque del greeter, con `avatarWarnings` informativos. Las animaciones funcionan (despliegue de Login Edge y
capturas).

**D2-1, teclado virtual en X11.** Con el greeter en X11, SDDM exporta `QT_IM_MODULE=qtvirtualkeyboard`
(`InputMethod=qtvirtualkeyboard` en `/usr/lib/sddm/sddm.conf.d/general.conf` de CachyOS). Al enfocar la contraseña,
Qt abre su teclado virtual como ventana aparte que tapa la mitad inferior: reloj y tira de usuarios. Login Edge queda
visible y el teclado físico funciona. En Wayland, SDDM no exporta `QT_IM_MODULE` y no aparece. Ver la propuesta en §7.

---

## 4. D3 — Autenticación y PAM (L7)

Hechos de la plataforma, comprobados:
- SDDM 0.21 aborta en silencio un segundo `login` mientras uno sigue en curso (cadena «Existing authentication ongoing,
  aborting» en `/usr/bin/sddm`).
- La VM usa `pam_faillock` (por defecto: 3 intentos y 10 minutos).

| Caso | Antes | Ahora (`Greeter.qml`) | Prueba |
|---|---|---|---|
| Autenticación lenta: timeout de la interfaz | se podía reenviar; SDDM lo ignoraba y otra vez «No response» | `attemptPending` sobrevive al timeout; un nuevo envío no llega a SDDM y se avisa «Still waiting for the login service to answer the previous attempt» | `test_no_second_login_while_sddm_has_not_answered` |
| Intro repetido | ya protegido mientras `busy` | también tras el timeout | ídem (`loginCount` = 1) |
| Respuesta tardía | `loginFailed` tardío borraba y decía «Incorrect password» como si fuera del intento nuevo | se aplica al intento pendiente; `loginSucceeded` tardío se respeta | `test_late_success_after_the_timeout_is_honoured` |
| Motivo de PAM | tapado por «Incorrect password» | los avisos de PAM del intento (salvo el genérico «Authentication failure») se muestran en su lugar | `test_pam_reason_is_not_replaced_by_incorrect_password`; **VM real**: «The account is locked due to 3 failed logins. (10 minutes left to unlock)» |
| `LoginFailed` doble de SDDM 0.21 | sin efecto visible | ignorado el segundo | ídem |
| Cambio de usuario durante la autenticación | bloqueado | sigue bloqueado | `test_user_cannot_change_while_authenticating` |
| Contraseña incorrecta / reintentos | — | «Incorrect password», campo vacío, nuevo intento | bloque 1.2 (VM) y pruebas existentes |

No se tocó PAM ni ninguna política de autenticación. La cuenta se desbloqueó con `faillock --reset` tras la prueba.

**Pendiente/limitación:** un PAM lento real (fprintd, LDAP) no se montó en la VM, porque exigiría cambiar su PAM.
SDDM 0.21 no ofrece al tema preguntas adicionales de PAM, sólo avisos (`informationMessage`), y esos se muestran.

---

## 5. D4 — Pantallas y resoluciones (L8)

- **Barrido automático** (`tst_greeter.test_everything_fits_on_screen`): 12 tamaños lógicos (640×480 … 3840×2160,
  ultra-anchos, verticales; los escalados entero y fraccional se reducen a tamaños lógicos: 4K a 2x = 1920×1080; 1080p
  a 1,25x = 1536×864) × 4 configuraciones (por defecto; `uiScale=2`, `fontScale=1.5`, `notchExpandedWidth=720`;
  `uiScale=0.5`; reloj abajo a la derecha a 2x) × 4 estados (recogido, contraseña, sesiones, confirmación de energía).
  Ningún elemento (Login Edge, páginas, reloj, tira de usuarios) fuera de la pantalla, con software y con OpenGL.
  Con la configuración por defecto ya cabía todo.
- **D4-2:** `maxBodyWidth` limita el cuerpo de Login Edge al ancho de la pantalla (menos los hombros y un margen). Sin
  efecto con valores normales.
- **D4-3:** el reloj no baja del borde inferior.
- **L8 (D4-1):** `screenCount` (`Qt.application.screens.length`); con una sola pantalla, el formulario aparece aunque
  no esté marcada como principal (`test_single_screen_without_primary_still_logs_in`). La prueba de pantalla
  secundaria declara dos pantallas, y el escenario `secondary` de la vista previa también.
- **Cambios de resolución reales** (VM, greeter X11, `xrandr` en caliente): 640×480, 800×600, 1280×1024 (5:4),
  1920×1080, 2560×1080 (21:9), 3840×2160 y vuelta a 1280×800, con Login Edge recogido y desplegado (Intro con
  `virsh send-key`): disposición correcta en todos. Única incidencia: D1-3, corregida.
- **Teclado:** pruebas existentes (Tab/Shift-Tab, flechas, Intro/Esc) y, en la VM, Intro y Esc reales.

---

## 6. D5 — Estabilidad de Sumi Settings

| Investigación | Resultado |
|---|---|
| `ResourceWarning: 35 uncollectable objects` | El editor real (offscreen, `-X dev`) también lo emite al cerrar. Un PySide6 mínimo (aplicación + QML) no; importar el módulo del backend, sí. Acotado a **una sola `Property` de PySide6 en una subclase de `QObject`**: 1 objeto no recolectable al cerrar (el backend declara ~34). Tras las pruebas, `gc.garbage` = 0 y no hay tipos en ciclos en `atexit`: aparece en la finalización del intérprete. **Comportamiento de PySide6 6.12 con Python 3.14, no una fuga de Sumi.** Sin corrección en el producto; reproducible en 6 líneas para un informe upstream |
| Memoria | Ventana completa offscreen con la CLI falsa: 2000 ciclos de cambio + escritura con `--expect` + vista previa + cambio de sección/página. RSS: 122 MiB → ~400 MiB en los primeros 250 ciclos (cachés de QML, glifos y la imagen de 1280×720 decodificada en cada ciclo, con renderizado software); **después, meseta** (+4 MiB entre los ciclos 250 y 2000). Sin optimizaciones especulativas |
| Procesos externos | 0 `QProcess` vivos tras 600 y 2000 ciclos y tras cerrar |
| Temporizadores | 4 `QTimer` del backend, 0 activos al terminar y al cerrar |
| Conexiones duplicadas | Ninguna creación dinámica (`connect`/`createObject`) en el QML del editor; en el backend, una conexión por proceso, que se destruye con él |
| Vista previa | `Image` con `cache: false` y URL con `?v=N` |
| Operaciones privilegiadas | El autor comprobó en el bloque 1.3 que la ventana responde con el diálogo de polkit abierto; prueba existente de que la cola sigue mientras espera polkit |
| Arnés frente a producto | El aviso de `gc` y la memoria de calentamiento no son defectos del producto; el arnés no necesitó cambios salvo el escenario `secondary` |

---

## 7. Propuesta pendiente de aprobación: teclado virtual en X11 (D2-1)

Opciones (no implementadas: es un cambio de interfaz):
1. **Recomendada:** que el tema gestione el teclado virtual con un `InputPanel` dentro de la escena, oculto por defecto
   y con un botón en Login Edge (estilo Black Frost) para mostrarlo. Útil para pantallas táctiles, sin tapar nada a
   quien teclea. Lo mismo hace breeze.
2. Documentar que, con teclado físico, conviene `InputMethod=` vacío en un `drop-in` de SDDM (decisión del
   administrador; Sumi no cambia la configuración de SDDM).

---

## 8. Cambios y pruebas

Archivos: `theme/sumi/components/{Greeter,Avatar,UserStrip}.qml`, `tools/sumiconf/{probe,greeterlog,avatar}.py`,
`system/sumi-sddm-helper` (`avatarWarnings` en la prueba previa), `tools/sumi-sddm` (texto de `system log`),
`tools/harness/Render.qml` (escenario `secondary`), `tests/qml/{tst_greeter,tst_avatar}.qml`,
`tests/py/{test_helper,test_greeterlog,test_avatar}.py`, `docs/CLI-JSON.md`, `README.md`. En total: 16 archivos, +397/−35
sobre `b5a3809`.

Pruebas nuevas:
- **QML (+8):** `test_single_screen_without_primary_still_logs_in`, `test_no_second_login_while_sddm_has_not_answered`,
  `test_late_success_after_the_timeout_is_honoured`, `test_pam_reason_is_not_replaced_by_incorrect_password`,
  `test_user_cannot_change_while_authenticating`, `test_everything_fits_on_screen`,
  `test_round_image_survives_a_size_change`, `test_only_root_directories_are_loaded`. Además se ajustaron
  `test_secondary_screen_primary_mode` y `test_avatar_fallbacks`.
- **Python (+5):** `AvatarWarnings` (2), `test_unloadable_avatar_is_a_warning_not_a_problem`, `SddmUsesPolicy` (2).
  Además se ajustó `test_real_problems_are_still_problems_after_a_later_change`: un fallo de avatar ya no es problema
  real; ahora usa el wallpaper.

| Suite | Antes (`b5a3809`) | Después |
|---|---|---|
| Python | 261 | **266 OK** |
| QML, software | 57 | **65** |
| QML, OpenGL | 57 | **65** (estable en 3 ejecuciones) |
| `gen --check` / `qmllint` (tema y arnés) | OK / 0 | OK / 0 (`screenCount` con una supresión anotada: `Qt.application.screens` existe en ejecución y qmllint no lo conoce) |
| `check()` de `makepkg` | — | 82 + 14 + 40 OK |

Paquetes experimentales (`build/test-phase-d/`, ignorado por git; `pkgrel=0.3`, por debajo de 0.6.5-1):

| Paquete | sha256 |
|---|---|
| `sumi-sddm-0.6.5-0.3-any.pkg.tar.zst` | `425f58bfd85ce22afddd423267fd22f2ac89bbc2b0f4bd7e46b22824c48e6231` |
| `sumi-sddm-editor-0.6.5-0.3-any.pkg.tar.zst` | `18f5d19d83831ad4bd769afbcbe2921c8c003ff2f36470864e7e228c2bf0b390` |

---

## 9. Entorno virtual: limitaciones y estado

- **Varios monitores:** `virtio-vga` con una sola salida; añadir otra exige cambiar la definición de la VM
  (infraestructura). Cubierto por L8 (pruebas) y por el smoke de varias pantallas offscreen. **Pendiente** en hardware o
  con autorización.
- **Escalado fraccional real del greeter Wayland:** no configurado en la VM; cubierto con los tamaños lógicos y los
  cambios de resolución reales en X11.
- **Sesión Plasma X11:** no existe en Plasma 6.8; la sesión X11 se probó con Openbox.
- **PAM lento real:** no montado (habría que tocar PAM).
- **Timeout gráfico de más de 10 minutos con el diálogo de polkit:** sigue pendiente (opcional).
- **Incidencia del proceso:** la regla de polkit de pruebas (`YES`) quedó activa durante la ronda gráfica A por
  descuido mío. Tu `apply` de las 09:30:08 entró sin contraseña. No afecta a las observaciones del greeter; se retiró en
  cuanto se detectó.
- **Acceso de pruebas:** el anfitrión se reinició y se perdió la clave SSH de la sesión; se generó otra y se sustituyó
  en `authorized_keys` (sigue habiendo una sola, sólo desde la red NAT).
- **Estado final de la VM:**
  - `sumi-sddm 0.6.5-0.3` (+ editor) y greeter Wayland;
  - instalados para D2/D4: `openbox`, `xterm` y `xorg-xrandr`;
  - sin regla de polkit de pruebas, `prueba` sin `$HOME` (como estaba) y faillock limpio;
  - instantáneas `pre-phase-d-x11` → `post-phase-d`.

## 10. Pruebas manuales que requirieron al autor (hechas)

- Ronda A: greeter con un avatar FIFO (sin wallpaper ni avatar: confirmó D1-2) y bloqueo de faillock (mensaje correcto).
- Ronda B: greeter X11 (visual, teclado virtual), Openbox y Plasma Wayland desde X11.
- Ronda B3: Openbox desde el greeter Wayland.

## 11. Riesgos residuales

- D2-1 (teclado virtual en X11) abierto hasta decidir la propuesta.
- Avatares: con la política nueva, un usuario con `~/.face.icon` en un `$HOME` legible deja de verlo en Sumi hasta que
  use AccountsService.
- `avatarWarnings` puede contar avisos benignos (el respaldo de AccountsService de un usuario sin icono). Sólo informa.
- Memoria de calentamiento del editor (~400 MiB en uso intensivo offscreen con software): acotada, pero alta. Medirlo
  en una sesión real si preocupa.
- Lo pendiente de §9.

Fin de la fase D. Espero aprobación antes de continuar (y una decisión sobre §7).
