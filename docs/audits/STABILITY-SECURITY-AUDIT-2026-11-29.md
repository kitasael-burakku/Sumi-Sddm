# Sumi-SDDM — Auditoría de estabilidad y seguridad (Fase 1)

| | |
|---|---|
| Fecha | 2026-11-29 |
| Versión auditada | `0.6.5` (`VERSION`, `PKGBUILD pkgver=0.6.5 pkgrel=1`), commit `83c2467`, árbol limpio |
| Instalado en el anfitrión | `sumi-sddm 0.6.5-1`, `sumi-sddm-editor 0.6.5-1`; los archivos instalados son idénticos al repositorio (comparados con `cmp`/`diff -r`) |
| Entorno | Arch/CachyOS, SDDM 0.21.0-8, Qt 6.12.0, Python 3.14.10, PySide6 6.12.0; `display-manager.service` → `sddm.service`; tema Sumi activo y configuración aplicada |
| Alcance | CLI `sumi-sddm`, helper privilegiado, módulos `sumiconf`, editor «Sumi Settings», greeter, empaquetado Arch, integración con Sumi Shell, pruebas |
| Restricciones respetadas | Sin cambios de código, sin root, sin pkexec, sin tocar `/etc`, `/usr` ni `~/.config/sumi-sddm` (hash comprobado antes y después), sin reiniciar SDDM, sin commits. Única escritura: este informe |

Leyenda de evidencia usada en todo el documento:

- **Confirmado**: reproducido en esta auditoría (comando y salida en el informe).
- **Confirmado por lectura**: el comportamiento se deduce sin ambigüedad del código, pero no se ejecutó.
- **Potencial**: riesgo plausible que depende de condiciones no reproducidas aquí; incluye cómo reproducirlo.

---

## 1. Resumen ejecutivo

Sumi-SDDM está en buen estado. El límite de privilegios está bien diseñado: un único helper root con verbos fijos,
entrada por stdin con formato cerrado, revalidación estricta independiente de la CLI y la GUI, escrituras atómicas
sin seguir enlaces, bloqueo, respaldos y una prueba previa con el greeter real como usuario `sddm` antes de tocar lo
que verá la pantalla de inicio. polkit exige contraseña de administrador cada vez y sólo en sesión local activa. No
se ha encontrado ninguna vulnerabilidad **Critical** ni **High**: ni inyección de órdenes (no hay ningún `shell=True`,
`os.system` ni `sh -c` en el proyecto), ni path traversal (probado contra el helper), ni escalada de privilegios.

Los problemas reales son de robustez y de coherencia:

| Severidad | Nº | Lo más relevante |
|---|---|---|
| Critical | 0 | — |
| High | 0 | — |
| Medium | 3 | El helper devuelve error **después** de haber aplicado el cambio (confirmado); `rollback` no hace lo que dice la documentación (confirmado); otro usuario local podría bloquear `apply/activate` con un avatar ilegible (potencial) |
| Low | 13 | Excepciones sin capturar que rompen el contrato JSON (confirmado en CLI y helper); `system status` falla si la configuración del usuario está rota; «sin agente de polkit» se presenta como «cancelado»; orden de respaldos por hora local; sin detección del display manager activo; carreras en el greeter con PAM lento; empaquetado |
| Informational | 12 | No existen completions de shell; ganchos de prueba en código de producción; detalles de UX |

Pruebas: 193 pruebas Python y 57 QML pasan; `gen --check` OK; `qmllint` sin avisos en el tema y uno en el editor;
el editor arranca offscreen sin avisos QML; 17 casos de entrada malformada contra el helper (raíz falsa) y 20
escrituras concurrentes contra la CLI se comportan como se espera salvo lo indicado en los hallazgos.

---

## 2. Arquitectura actual

```
 usuario (sin privilegios)                                   root                         usuario sddm
 ─────────────────────────                                   ────                         ────────────
 Sumi Shell Settings ─┐
 (Quickshell, QML)    │  argv + --json + --expect
 Sumi Settings ───────┼──────────────► /usr/bin/sumi-sddm ──► pkexec ──► sumi-sddm-helper ──► setpriv ──► sddm-greeter-qt6
 (PySide6 + QML)      │                (python3 -I -B)        polkit      (python3 -IB,          (--reuid sddm,   --test-mode
 terminal ────────────┘                     │                 auth_admin   verbos fijos,          no_new_privs)    offscreen,
                                            │                              stdin formato 1)                        copia en /run
                                            ▼                                   │
                        ~/.config/sumi-sddm/ (theme.conf.user,                 ▼
                        backgrounds/user.*, .lock, .prev)        /usr/share/sddm/themes/sumi/{theme.conf.user,backgrounds/user.*}
                        ~/.cache/sumi-sddm/ (preview, edit, avatar)  /etc/sddm.conf [Theme] Current
                        AccountsService (avatar, D-Bus, sin root)    /var/lib/sumi-sddm/ (0700: state.json, backups/, log, lock)

 Greeter real: sddm (root) ─► sddm-greeter-qt6 (usuario sddm) ─► theme/sumi/Main.qml ─► components/Greeter.qml
               lee theme.conf + theme.conf.user (QSettings) ─► config.js (lectura tolerante: nunca falla)
```

Componentes (líneas de código aproximadas):

| Componente | Archivos | Papel |
|---|---|---|
| CLI | `tools/sumi-sddm` (1174), `tools/sumiconf/*.py` (~1300) | Configuración del usuario, vista previa, avatar, puente con el helper. Nunca usa privilegios |
| Helper | `system/sumi-sddm-helper` (729) | Única parte root. Verbos `status probe apply reset rollback activate deactivate` |
| polkit | `system/org.sumi.sddm.helper.policy` | `allow_active=auth_admin`, `allow_any/inactive=no`, `exec.path` fijo |
| Editor | `editor/sumi_sddm_editor/` (`backend.py` 809 + 24 QML) | Cliente de la CLI (contrato JSON api 1), cola de procesos, sin escribir archivos por su cuenta |
| Greeter | `theme/sumi/` (`Greeter.qml` 942 + 13 componentes) | Tema SDDM Qt 6. Toda la lógica en `Greeter.qml`, probada con modelos simulados |
| Integración | `integration/sumi-shell/` | Copias de referencia y herramientas de entrega al árbol de Sumi Shell |
| Paquetes | `packaging/arch/` | `sumi-sddm` (tema, CLI, helper) y `sumi-sddm-editor` (PySide6) |

---

## 3. Inventario de superficies de ataque

| # | Superficie | Quién controla la entrada | Quién la procesa | Controles existentes (verificados) |
|---|---|---|---|---|
| S1 | `pkexec sumi-sddm-helper <verbo> [TEMA]` | cualquier proceso del usuario (requiere contraseña admin) | root | `exec.path` fijo; verbos en lista blanca; `TEMA` con `^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$` y debe existir; máximo de argumentos (`helper:699`) |
| S2 | stdin de `apply` (cabecera JSON + conf + imagen) | usuario | root | cabecera ≤4096 B con claves exactas; tamaños acotados (64 KiB / 40 MiB); sin datos de más; UTF-8; `ini.parse` + `strict` del esquema; imagen por cabecera, tipo coherente con la extensión; rutas de sistema sólo `/usr/share/…` sin `..` ni `//` (`helper:403-458`, `schema.py:272-286`) |
| S3 | Variables de entorno del helper | usuario (vía sudo -E) | root | `-I` (ignora `PYTHON*` y el sitio del usuario); `SUMI_SDDM_HELPER_ROOT/PROBE` rechazadas como root (`helper:48-51`); rutas absolutas para `journalctl`, `setpriv`, greeter |
| S4 | Código del helper | root/paquete | root | se niega a correr como root si él, `sumiconf/*.py` o el esquema no son de root o son escribibles por otros, o si no está en `/usr/lib/sumi-sddm` (`helper:76-89`) |
| S5 | Directorio del tema, `/etc/sddm.conf`, `/var/lib/sumi-sddm` | root | root | `O_NOFOLLOW`, dueño root, sin escritura de grupo/otros, `0700` en el estado; temporal + fsync + rename (`helper:132-206`) |
| S6 | Prueba previa | contenido del usuario (conf + imagen) | greeter como `sddm` | copia en `/run/sumi-sddm-stage-*` (mkdtemp), `setpriv --no-new-privs --init-groups`, `env -i`, `--test-mode` offscreen, 5 s (`helper:320-384`) |
| S7 | Lista de usuarios y avatares que ve el greeter (también en la prueba previa) | **cada usuario local** (`~/.face.icon`, AccountsService) | greeter como `sddm` | ver hallazgo M3 |
| S8 | `~/.config/sumi-sddm/*` | usuario (o malware con su UID) | CLI del usuario | lectura sin seguir enlaces, tamaño acotado, validación estricta; `flock` + `--expect` |
| S9 | Argumentos de la CLI desde GUIs | Settings / editor | CLI | `argv` sin shell; claves del esquema; rutas absolutas desde el diálogo |
| S10 | AccountsService (`SetIconFile`) | usuario | accountsservice (root) | PNG recortado ≤1 MiB por Qt; polkit `change-own-user-data` del sistema |
| S11 | `config edit` (`$VISUAL`/`$EDITOR`) | usuario | proceso del usuario | `shlex.split`, sin shell, validación antes de guardar, `--expect` implícito |
| S12 | Journal (`system log`) | greeter/daemon | CLI del usuario | sólo recuentos; sin nombres ni contraseñas |
| S13 | Contraseña en el greeter | persona en la pantalla | QML → `sddm.login` | `echoMode Password`, sin selección con ratón, `wipe()` vacía también el deshacer; nunca se registra (`Greeter.qml:18-20`, `InputField.qml:27,82-87`) |

Ninguna superficie unprivileged→root permite escribir fuera de: `theme.conf.user`, `backgrounds/user.<ext>` del
tema, la clave `[Theme] Current` de `/etc/sddm.conf` y `/var/lib/sumi-sddm/`. Confirmado por lectura de todas las
llamadas de escritura del helper (`write_atomic`, `mkdir`, `unlink`, `rmtree`) y por la batería de fuzzing (§6.4).

---

## 4. Matriz de comandos de la CLI

Códigos de salida comunes: `0` correcto · `1` error (JSON con `--json`, texto en stderr sin él) · `2` uso (de
argparse: texto en stderr y **sin JSON**, documentado en `docs/CLI-JSON.md`). Salida correcta siempre en stdout.

| Orden | L/E | Priv. | Bloqueo | `--json` | `--expect` | Escenarios de fallo comprobados (✔ correcto · ✘ hallazgo) |
|---|---|---|---|---|---|---|
| `version` | L | no | — | sí | — | ✔ |
| `config path` | L | no | — | sí | — | ✔ |
| `config schema` | L | no | — | sí | — | ✔ |
| `config show` | L | no | compartido | sí | — | ✔ sección ajena, ✔ no UTF-8, ✔ enlace simbólico (`io`), ✘ entero de >4300 dígitos → traceback (L1) |
| `config get CLAVE` | L | no | compartido | sí | — | ✔ clave desconocida con sugerencia; ℹ texto `True`/`1.0` (I5) |
| `config set K=V…` | E | no | exclusivo | sí | sí | ✔ todo o nada, ✔ 20 escrituras paralelas con el mismo `--expect`: 1 `ok` + 19 `conflict`, ✔ 20 sin `--expect`: todas `0`, archivo coherente, ✘ entero enorme → traceback (L1) |
| `config unset K…` | E | no | exclusivo | sí | sí | ✔ |
| `config edit` | E | no | compartido→exclusivo al guardar | no (doc.) | implícito | ✔ `$VISUAL` inexistente, ✔ comillas sin cerrar, ✔ editor con código ≠0, ✔ sin cambios; ℹ no cae a `$EDITOR` (I6) |
| `config validate [F]` | L | no | — | sí | — | ✔ |
| `config reset` / `restore` | E | no | exclusivo | sí | sí | ✔ enlace en `theme.conf.user` (`io`) |
| `config fonts` | L | no | — | sí | — | ✔ sin `fc-list` → `missing` |
| `wallpaper set F` | E | no | exclusivo | sí | sí | ✔ ruta con espacios y `#`, ✘ ruta que empieza por `-` (L9) |
| `wallpaper clear` / `info` | E / L | no | excl. / comp. | sí | sí / — | ✔ |
| `avatar set F` / `clear` / `info` | E / E / L | no (D-Bus) | **ninguno** (L10) | sí | — | potencial: carrera entre dos `avatar set` |
| `system status` | L | no | compartido | sí | — | ✘ falla entero si la configuración del usuario es inválida (L2) |
| `system log [--boot N]` | L | no (journal) | — | sí | — | ✔ (el usuario está en `wheel`); sale 1 con `ok:true` si hubo problemas (documentado) |
| `system probe` | L (root) | pkexec | flock helper | sí | — | potencial M3 |
| `system apply` | E (root) | pkexec | compartido + flock helper | sí | — (envía `stamp`) | ✘ M1, ✘ L1 |
| `system reset` / `rollback` | E (root) | pkexec | flock helper | sí | — | ✘ M1, ✘ M2, ✘ manifiesto dañado → traceback (L1) |
| `system activate` / `deactivate [T]` | E (root) | pkexec | flock helper | sí | — | ✔ `T` con `../`, `-x` rechazados; ✘ L6 |
| `install --user` / `--status` / `uninstall --user` | E / L / E | no | flock propio | sí | — | no ejecutado (escribiría en `~/.local`); revisado por lectura: no pisa lanzadores ajenos ni sigue enlaces |
| `preview` | E (caché) | no | lock propio (60 s) + compartido | sí | — | ✔ tamaño validado; ✘ `qml` ausente → `sys.exit` sin JSON; ✘ timeout de 90 s → traceback (L1) |
| `try --yes` | — | no | lock propio | no (doc.) | — | no ejecutado (abre ventana y toma el teclado) |
| `gen`, `lint`, `test`, `render`, `smoke`, `check` | dev | no | — | no | — | `gen --check` y QML/Python ejecutados; `unsupported` fuera del checkout |

Verbos del helper (`sumi-sddm-helper`): `status` sin root; el resto exige root (o raíz de pruebas) y toma un `flock`
no bloqueante (`busy` si otro está en curso). Uso incorrecto → JSON `code: usage`, salida 2.

**Respeto de `$VISUAL`/`$EDITOR`**: correcto (`$VISUAL` primero, admite argumentos, sin shell). **stdout/stderr**:
correcto salvo los tracebacks de L1 y el `sys.exit` de `qt_tool`. **Idempotencia**: `config set` no reescribe si
no cambia nada; `system apply` responde `changed:false` si lo aplicado ya coincide; `activate`/`deactivate`
responden `changed:false` si ya estaban así; `reset` sin nada aplicado → `changed:false`. **Coherencia
documentación/ayuda/implementación**: todas las órdenes citadas en `README.md`, `docs/*.md` y las GUIs existen;
única discrepancia de comportamiento: M2.

---

## 5. Completions de shell

**Estado: no existen.** Ningún archivo del repositorio ni del paquete instala completions (búsqueda en el árbol,
`pacman -Ql sumi-sddm sumi-sddm-editor`, `/usr/share/{bash-completion,zsh/site-functions,fish/vendor_completions.d}`
y `~/.config/fish/completions`). Shells soportados actualmente: ninguno. No hay sintaxis, cobertura, rendimiento
ni efectos secundarios que auditar.

Datos útiles para diseñarlas (medidos):

- Arranque de la CLI instalada: ~52 ms (`version`, `--help`, `config schema --json`); Python vacío: ~12 ms.
  Una completion que llame a la CLI en cada tabulación es viable, pero una estática es instantánea.
- Valores contextuales que tendría sentido completar: claves de `config set/get/unset` (`CLAVE=`), valores de las
  claves `enum` y `bool`, `preview --scenario/--size/--backend`, archivos de imagen para `wallpaper/avatar set`,
  temas instalados para `system deactivate` (`/usr/share/sddm/themes/*/metadata.desktop`, lectura sin privilegios).
- Ninguna completion debe invocar `system` (lanzaría pkexec), `try`, `preview` ni `avatar`.

**Viabilidad de una fuente de verdad común** (no implementado, como se pidió):

| Opción | Cómo | Ventajas | Riesgos |
|---|---|---|---|
| A. Generador propio desde argparse | Extraer la construcción del parser de `main()` a `build_parser()`; `sumiconf/gen.py` recorre `parser._actions` y escribe bash/zsh/fish; claves y enums desde `config-schema.json` | Sin dependencias; `gen --check` ya existe y detectaría completions desincronizadas; el paquete las instala estáticas | `_actions`/`_SubParsersAction` son API privada de argparse (estable en la práctica desde hace años, pero sin garantía) |
| B. Tabla declarativa de órdenes | Un módulo con la lista de órdenes/opciones/tipos de argumento, del que se construyen argparse **y** las completions | API pública; la tabla también podría alimentar la ayuda y `CLI-JSON.md` | Refactor de `main()` más grande; riesgo de romper la ayuda actual |
| C. Completion dinámica | Orden oculta `sumi-sddm __complete <palabras>` que responde candidatos | Siempre sincronizada | ~50 ms por tabulación; ejecuta Python en cada pulsación; más superficie |
| D. Biblioteca (shtab, argcomplete) | — | — | Introduce dependencias: **descartada** por las restricciones |

Recomendación: **A** a corto plazo (con una prueba que compare las órdenes del parser con las de las completions
generadas), migrando a **B** si la CLI sigue creciendo. Instalación en el paquete:
`/usr/share/bash-completion/completions/sumi-sddm`, `/usr/share/zsh/site-functions/_sumi-sddm`,
`/usr/share/fish/vendor_completions.d/sumi-sddm.fish`. Criterios: sin efectos secundarios, sin pkexec, sin red,
rutas con espacios entre comillas, `namcap` limpio.

---

## 6. Resultados de pruebas

Todas ejecutadas sin root, con `HOME`/`XDG_*` temporales en el scratchpad de la sesión o con la raíz falsa del
helper (`SUMI_SDDM_HELPER_ROOT`). `git status` limpio y hash de `~/.config/sumi-sddm/theme.conf.user` idéntico
antes y después.

### 6.1 Suites existentes

| Suite | Resultado | Notas |
|---|---|---|
| `python3 -B -m unittest discover -s tests/py` (offscreen) | **193 OK** en 108,6 s | Incluye la prueba previa con el greeter real como el usuario (offscreen, raíz falsa) |
| `qmltestrunner -input tests/qml` (software) | **57 pasadas**, 0 fallos | 2 `QWARN` esperados de `test_avatar_fallbacks` (`Cannot open: file:///nonexistent/avatar.png`) |
| `tools/sumi-sddm gen --check` | OK | |
| `qmllint` del tema (como `cmd_lint`) | 0 avisos en 14 archivos | |
| `qmllint` del editor | 1 aviso | `ChoiceBox.qml:74` `Member "Window" not found` (I12) |
| Editor offscreen 15 s con XDG temporales | 0 avisos QML | Usa la CLI instalada; sólo lecturas del sistema |

No ejecutadas a propósito: `sumi-sddm check` y `render` (escriben en `tests/out` dentro del repositorio), `makepkg`
(escribe en `packaging/arch/`), `try` (toma el teclado de la sesión), `install --user` (escribe en `~/.local`),
cualquier `system` con pkexec y cualquier prueba de autenticación real.

### 6.2 Inventario de cobertura

| Área | Pruebas | Cubierto | Sin cobertura |
|---|---|---|---|
| Esquema y validación | `test_config.py`, `tst_config.qml`, `config-vectors.js` | paridad Python/QML, rutas, colores, rangos | enteros enormes (L1) |
| Contrato JSON | `test_contract.py` | campos, códigos, mensajes en inglés, `--expect` | excepciones no capturadas |
| Helper | `test_helper.py` (raíz falsa) | 15 entradas inválidas, enlaces, permisos, bloqueo, respaldos, activación | fallo tras el commit (M1), manifiesto/estado dañados, reloj hacia atrás |
| Editor | `test_editor_backend.py`, `test_editor_ui.py` (CLI falsa) | cola, conflictos, pkexec cancelado, foco, tema claro/oscuro | CLI que responde sin JSON por traceback |
| Greeter | `tst_greeter.qml` (44), `tst_avatar.qml` | teclado, fallo/éxito, timeout, sin sesiones, entrada manual, energía, multipantalla, config inválida | respuesta tardía tras el timeout (L7), ninguna pantalla primaria (L8), autenticación real |
| Avatar / journal / paquete | `test_avatar.py`, `test_greeterlog.py`, `test_packaging.py` | busctl falso, resumen del journal, contenido y permisos del paquete | concurrencia de `avatar set`; instalación/actualización/desinstalación reales |
| Completions | — | — | no existen |

### 6.3 Inyección de fallos en la CLI (HOME temporal)

| Caso | Resultado |
|---|---|
| `config set notchRadius=<5000 dígitos> --json` | ✘ `ValueError: Exceeds the limit (4300 digits)` → traceback, salida 1, **sin JSON** |
| Mismo valor dentro de `theme.conf.user` + `config show --json` | ✘ traceback |
| `config set --json` sin pares / `--expect zz` | ✔ argparse, salida 2, texto en stderr (documentado) |
| `[Other]` en el archivo → `config show`, `system status`, `wallpaper info` | ✔ `invalid` en los tres; ✘ `system status` no informa del estado del sistema (L2) |
| Archivo no UTF-8 | ✔ `invalid` |
| `theme.conf.user` enlace a `/etc/hostname` → `show`, `set`, `reset` | ✔ `io` en los tres; el enlace no se sigue ni se sustituye |
| 20 × `config set` paralelos con el mismo `--expect` | ✔ 1 `ok`, 19 `conflict` |
| 20 × `config set` paralelos sin `--expect` | ✔ 20 × salida 0, archivo final válido, sin temporales sueltos |
| `$VISUAL` inexistente / `"` sin cerrar / `false` / `true` | ✔ error claro / ✔ / ✔ «no se cambió nada» / ✔ «sin cambios» |
| `PATH=/nonexistent config fonts` | ✔ `missing` |
| `wallpaper set "…/my pics/a b#c.png"` | ✔ |
| `wallpaper set -x.png` | ✘ argparse lo toma como opción (L9) |

### 6.4 Fuzzing del helper (raíz falsa, sin root)

| Entrada | Resultado |
|---|---|
| Entero de 5000 dígitos en la conf | ✘ traceback, salida 1, sin JSON (L1) |
| `{"format": true, …}` | ℹ aceptado (`True == 1`) (I7) |
| `"conf": 0.0` | ✔ `invalid` |
| Cabecera sin `\n` / datos de más / conf más corta que lo anunciado / no UTF-8 | ✔ `invalid` en los cuatro |
| `background="/usr/share/../etc/shadow.png"` | ✔ `ruta no permitida` |
| `background` en `/usr/share` inexistente | ✔ `invalid` |
| `deactivate ../x`, `deactivate -x` | ✔ `invalid` |
| `apply x` (argumento de más) | ✔ `usage`, salida 2 |
| `rollback` con `manifest.json` dañado | ✘ `JSONDecodeError` → traceback (L1); no escribe nada (el fallo ocurre antes del respaldo) |
| `apply` con `state.json` dañado | ✘ **responde `io` pero el cambio QUEDA aplicado** (M1) |
| `activate` con `state.json` dañado | ✔ `io` antes de escribir |
| `status` con `state.json` dañado | ✔ responde sin `previousTheme` |

---

## 7. Hallazgos

Formato: severidad · estado de la evidencia · ubicación · descripción · reproducción · impacto · solución ·
riesgo de regresión · criterio de aceptación.

### Critical

Ninguno.

### High

Ninguno.

### Medium

#### M1 — El helper informa de error después de haber aplicado el cambio
- **Estado**: Confirmado.
- **Ubicación**: `system/sumi-sddm-helper:596-598` (`apply`), `:607-609` (`reset`), `:622-625` (`rollback`),
  `:686-689` (`record`), `:717-725` (`main`).
- **Descripción**: `install_user_files()` escribe en el tema y **después** `record()` lee y reescribe `state.json`.
  Si `record()` falla (estado dañado, `ENOSPC`, error de E/S), la excepción sube a `main`, que responde
  `ok:false, code:io` y registra `error:io`, aunque el tema ya tenga la configuración nueva. En `rollback`, además,
  el respaldo consumido ya se ha borrado (`:624`) antes del fallo.
- **Reproducción**: raíz falsa; `apply` válido; escribir `{broken` en `var/lib/sumi-sddm/state.json`; `apply` con
  otra conf. Salida `{"ok": false, "code": "io", …}`, pero `theme.conf.user` contiene el valor nuevo y el log dice
  `apply error:io`.
- **Impacto**: la CLI responde «The login screen could not be changed», el editor y Settings muestran error y
  `inSync` cambia en sentido contrario al mensaje. La persona puede reintentar o hacer `rollback` sobre un estado
  que no es el que cree. No afecta a la autenticación ni a la seguridad.
- **Solución**: separar «commit» de «contabilidad». Opciones: (a) `load_state()` y validación del estado antes de
  escribir nada (falla pronto, como ya hace `activate`); (b) tras el commit, `record()` y `log()` en modo
  best-effort, devolviendo `ok:true` con `"warning": "state not recorded"`; (c) ambas. Borrar el respaldo de
  `rollback` sólo después de registrar.
- **Riesgo de regresión**: bajo; afecta a la ruta feliz del helper root, así que exige su batería completa.
- **Aceptación**: prueba nueva en `test_helper.py`: con `state.json` dañado, `apply/reset/rollback` o fallan sin
  tocar el tema, o responden `ok:true` con aviso; nunca `ok:false` con el tema cambiado. Lo mismo simulando un
  `OSError` en `save_state`.

#### M2 — `rollback` alterna entre dos estados; la documentación promete deshacer en cadena
- **Estado**: Confirmado (lectura + prueba existente que fija el comportamiento).
- **Ubicación**: `system/sumi-sddm-helper:613-626` y `:292-300`; `docs/FASE5-INSTALACION.md:48-49`
  («`rollback` deshace el último cambio, y el siguiente deshace el anterior»); comentario contradictorio en
  `helper:622-624`; `tests/py/test_helper.py:224-238` (asserta la alternancia; la variable `first` no se usa).
- **Descripción**: cada `rollback` crea un respaldo de tipo `rollback` del estado actual, que pasa a ser el más
  reciente. El siguiente `rollback` lo elige y vuelve al estado previo al primer `rollback`. Tras `apply A`,
  `apply B`, dos `rollback` dejan **B**, no el estado anterior a A.
- **Impacto**: la herramienta de recuperación documentada en `RECUPERACION.md:45` no permite retroceder más de un
  paso; quien encadene `rollback` esperando la cadena acaba donde empezó.
- **Solución**: decidir la semántica (decisión del autor): (a) **deshacer en cadena**: `latest_backup` ignora los
  respaldos `rollback` (o se guardan en una pila de «rehacer») y se añade `redo` si se quiere; (b) **alternar**:
  corregir la documentación y el comentario y renombrar la prueba. Recomendado (a).
- **Riesgo de regresión**: medio; cambia el comportamiento de un verbo root y la retención de respaldos.
- **Aceptación**: prueba `apply A → apply B → apply C → rollback ×2` deja A (opción a) o documentación y prueba
  coherentes (opción b); `RECUPERACION.md`, `FASE5-INSTALACION.md` y el comentario del código dicen lo mismo.

#### M3 — Un usuario local sin privilegios podría bloquear `apply/activate/rollback/probe` con un avatar ilegible
- **Estado**: Potencial (la regla de juicio y el formato del aviso están confirmados; falta reproducir la lista
  de usuarios del greeter en `--test-mode`).
- **Ubicación**: `tools/sumiconf/probe.py:16-18,27-39`; `theme/sumi/components/Avatar.qml:66-69`;
  `system/sumi-sddm-helper:352-360`.
- **Descripción**: `probe.judge` considera problema cualquier línea que contenga la URI del tema o «Cannot open».
  Si el greeter lista a otro usuario cuyo `~/.face.icon` existe pero no es legible por `sddm` (p. ej. `chmod 600`
  en un `$HOME` 0755), Qt registra `…/sumi/components/Avatar.qml:66:5: QML Image: Cannot open: …` (formato visto en
  `test_avatar_fallbacks`) y la prueba previa falla. Como el helper exige la prueba antes de cualquier escritura,
  un usuario local sin privilegios impediría al administrador aplicar, activar o volver atrás. `system log`
  marcaría también «PROBLEMAS» en cada arranque.
- **Reproducción (VM)**: dos usuarios; B con `$HOME` 0755 y `~/.face.icon` 0600; A (admin) ejecuta
  `sumi-sddm system probe`. Esperado si se confirma: `code: probe` con el aviso de `Avatar.qml`.
- **Impacto**: denegación de servicio de la administración del tema (no del inicio de sesión: el greeter real
  sigue funcionando con la inicial del usuario). `deactivate` no ejecuta la prueba, así que la recuperación sigue
  disponible.
- **Solución**: distinguir avisos no esenciales: ignorar en `judge` los fallos de carga de imagen procedentes de
  `Avatar.qml` (y, si se quiere, de `Background.qml`, que ya degrada a la tinta), registrándolos como `warnings`
  en la respuesta. Mantener como fatales los `TypeError`, `ReferenceError`, módulos ausentes y la falta de `ready`.
- **Riesgo de regresión**: bajo-medio; relajar el juicio no debe ocultar errores reales del tema.
- **Aceptación**: prueba unitaria de `judge` con una línea de `Avatar.qml … Cannot open` → `ok` con aviso; con un
  `TypeError` → fallo; reproducción en VM con el usuario B.

### Low

#### L1 — Excepciones sin capturar rompen el contrato JSON (CLI y helper)
- **Estado**: Confirmado (los tres primeros); confirmado por lectura (el resto).
- **Ubicación y casos**:
  1. `tools/sumiconf/schema.py:231-233`: `int(v)` lanza `ValueError` (límite de 4300 dígitos de Python ≥3.11),
     que no es `ConfigError`. Afecta a `config set/show/validate/edit` (`tools/sumi-sddm:1163-1170` sólo captura
     `ConfigError` y `OSError`) y al helper (`system/sumi-sddm-helper:436-438,717-725`).
  2. `system/sumi-sddm-helper:297`: `json.loads` de un `manifest.json` dañado en `rollback`.
  3. `system/sumi-sddm-helper:315`, `tools/sumi-sddm:551,739`, `tools/sumiconf/install.py:102`:
     `subprocess.TimeoutExpired` (journalctl 30 s, render 90 s, helper 600 s).
  4. `system/sumi-sddm-helper:334`: `pwd.getpwnam("sddm")` → `KeyError` si no existe el usuario.
  5. `tools/sumi-sddm:117-124`: `qt_tool` sale con `sys.exit(texto)` aunque se haya pedido `--json`.
- **Impacto**: salida 1 con traceback en stderr y sin JSON; el editor y Settings muestran «did not answer» o pasan
  a `broken` sin explicación. No hay corrupción: en los casos 1 y 2 el fallo ocurre antes de escribir.
- **Solución**: en `strict` capturar `ValueError` (o limitar la longitud con la regex: `^[+-]?\d{1,9}$`); en el
  helper, `ValueError`/`KeyError` de manifiestos → `HelperError("respaldo dañado", "io")`; capturar
  `TimeoutExpired` → `code: "timeout"` (o `io`); `qt_tool` → `ConfigError(code="missing")`; y una red de seguridad
  final en ambos `main` que convierta cualquier excepción en `{"ok": false, "code": "internal"}` (documentar el
  código nuevo en `CLI-JSON.md`, sin subir `api`).
- **Riesgo de regresión**: bajo.
- **Aceptación**: pruebas con entero enorme (CLI y helper), manifiesto dañado y greeter/qml ausentes devuelven JSON
  válido con `ok:false`.

#### L2 — `system status` falla entero si la configuración del usuario es inválida
- **Estado**: Confirmado.
- **Ubicación**: `tools/sumi-sddm:795-808` (llama a `system_package()` para calcular `inSync`).
- **Descripción**: con un `theme.conf.user` inválido, `system status` responde `invalid` y no informa del tema
  activo ni de lo aplicado, aunque el helper sí lo haya devuelto.
- **Impacto**: justo cuando algo está roto, la orden de diagnóstico no diagnostica. El editor muestra «The system
  state could not be read: …». La recuperación (`deactivate`) no depende de esto.
- **Solución**: si `system_package` falla, devolver el estado del helper con `inSync: null` y `configError`.
- **Riesgo de regresión**: bajo (campo nuevo; `inSync` puede ser `null`: revisar los dos clientes).
- **Aceptación**: con la conf rota, `system status --json` responde `ok:true`, `activeTheme`, `applied`,
  `inSync: null` y el error de la conf.

#### L3 — «No hay agente de autenticación» se presenta como «autenticación cancelada»
- **Estado**: Confirmado por lectura.
- **Ubicación**: `tools/sumi-sddm:819-822`; `editor/sumi_sddm_editor/backend.py:725-726`.
- **Descripción**: pkexec sale con 127 tanto si la autenticación falla como si no hay agente de polkit en la
  sesión («No authentication agent found», típico en escritorios mínimos o sesiones remotas). Ambos casos se
  traducen a `denied` / «Authentication cancelled · nothing changed».
- **Impacto**: en sesiones sin agente, la persona cree haber cancelado y no sabe que debe arrancar uno o usar la
  TTY. Es el caso que la memoria del proyecto deja pendiente (sesión no Hyprland).
- **Solución**: inspeccionar el stderr de pkexec («authentication agent») y devolver `code: "noagent"` (o `denied`
  con `message` específico y la orden de recuperación por TTY).
- **Aceptación**: prueba con un pkexec falso que imprime el mensaje real y sale 127.

#### L4 — Respaldos ordenados por nombre con hora local
- **Estado**: Potencial.
- **Ubicación**: `system/sumi-sddm-helper:276` (nombre `%Y%m%d-%H%M%S` local), `:286-288` (poda),
  `:296` (`latest_backup`); `:325` (`--since` del journal, también hora local).
- **Descripción**: con un cambio de hora (fin del horario de verano) o un reloj que retrocede, un respaldo nuevo
  puede ordenarse antes que otros: `rollback` elegiría uno antiguo y la poda podría borrar el más reciente.
- **Solución**: nombre con UTC y un contador monótono guardado en `state.json` (o `time.time_ns()`), y ordenar
  por el campo `time` del manifiesto.
- **Aceptación**: prueba que crea respaldos con nombres «desordenados» y comprueba qué elige `rollback`.

#### L5 — El respaldo original de `/etc/sddm.conf` se poda tras 8 operaciones
- **Estado**: Confirmado por lectura.
- **Ubicación**: `system/sumi-sddm-helper:73,286-288,662-672`.
- **Descripción**: el respaldo de `activate` cuenta en los 8 que se conservan. Tras 8 `apply`, `deactivate` ya no
  puede reponer el archivo byte a byte y sólo cambia `Current` (comportamiento de reserva correcto y documentado).
- **Solución**: conservar aparte el respaldo de activación vigente (`activateBackup`) al podar.
- **Aceptación**: `activate`, 10 × `apply`, `deactivate` → `/etc/sddm.conf` idéntico al original.

#### L6 — Sin detección del display manager activo
- **Estado**: Confirmado por lectura.
- **Ubicación**: `system/sumi-sddm-helper:629-648`; `tools/sumi-sddm:834-838`.
- **Descripción**: `activate` escribe `[Theme] Current=sumi` y responde «Sumi será la pantalla de inicio la
  PRÓXIMA vez» aunque `display-manager.service` sea GDM o LightDM (SDDM instalado pero inactivo). No cambia el
  display manager (correcto), pero el mensaje es falso en ese caso.
- **Solución**: en `status` y `activate`, leer sin privilegios `readlink /etc/systemd/system/display-manager.service`
  y añadir `sddmActive: bool`; si es `false`, `activate` sigue funcionando pero avisa. Nunca habilitar SDDM.
- **Aceptación**: raíz falsa con el enlace apuntando a `gdm.service` → `status.sddmActive=false` y aviso en
  `activate`.

#### L7 — El timeout de autenticación reactiva el formulario mientras el daemon puede seguir autenticando
- **Estado**: Potencial.
- **Ubicación**: `theme/sumi/components/Greeter.qml:356-369` (timer), `:335-344` (`onLoginFailed`).
- **Descripción**: tras `authTimeout` (5–120 s, 30 por defecto) el formulario vuelve a `idle`. Con PAM lento
  (lector de huellas, `pam_faillock`, LDAP/SSSD) la persona puede reenviar mientras el primer intento sigue en
  curso; un `loginFailed` tardío del primero borraría la contraseña del segundo y mostraría «Incorrect password».
- **Solución**: tras el timeout, mantener un indicador «intento en curso» e ignorar (o asociar) respuestas
  tardías; o no reactivar el envío hasta recibir respuesta, ofreciendo sólo cancelar/colapsar.
- **Aceptación**: prueba QML con un backend simulado que responde después del timeout; prueba en VM con
  `pam_faildelay`/fprintd.

#### L8 — `multiMonitor=primary` sin ninguna pantalla marcada como primaria deja sin formulario
- **Estado**: Potencial.
- **Ubicación**: `theme/sumi/components/Greeter.qml:50,393-395`; `theme/sumi/Main.qml:27`.
- **Descripción**: con `primary`, cada vista muestra el formulario sólo si `primaryScreen` es verdadero. Si el
  greeter no marca ninguna (configuraciones raras de Wayland o pantallas que aparecen tarde), ninguna vista tiene
  formulario ni acepta teclado. Con el valor por defecto (`all`) no ocurre.
- **Solución**: si `Qt.application.screens.length === 1`, mostrar siempre el formulario; documentar el riesgo en
  la ayuda de la clave.
- **Aceptación**: prueba QML con una sola pantalla no primaria → formulario visible.

#### L9 — `wallpaper set`: pasos no atómicos y rutas que empiezan por `-`
- **Estado**: Confirmado (la ruta con `-`); confirmado por lectura (el resto).
- **Ubicación**: `tools/sumi-sddm:485-499`; `tools/sumiconf/image.py:143-159`; `editor/sumi_sddm_editor/backend.py:626-632`.
- **Descripción**: (1) `wallpaper set -x.png` → argparse lo interpreta como opción; el editor no antepone `--`
  (sólo afecta a rutas escritas a mano y relativas). (2) Si la copia falla a medias queda `.user.<pid>.tmp`. (3) La
  copia nueva, el borrado de la anterior y la escritura de la conf son pasos separados (bajo bloqueo; una
  interrupción entre ellos deja la conf apuntando a un archivo borrado, recuperable con otro `wallpaper set`).
- **Solución**: `--` en los argv del editor y de Settings (o rutas absolutas siempre); `try/finally` que borre el
  temporal; borrar la copia vieja después de guardar la conf.
- **Aceptación**: `wallpaper set -- -x.png` y desde el editor con un archivo `-x.png`; prueba de fallo durante la
  copia sin temporales sueltos.

#### L10 — `avatar set` sin bloqueo y con rutas de caché compartidas
- **Estado**: Potencial (mismo UID; no es un límite de privilegios).
- **Ubicación**: `tools/sumi-sddm:629-646,663-677`.
- **Descripción**: dos `avatar set` simultáneos (terminal + editor o Settings) comparten
  `~/.cache/sumi-sddm/avatar/{avatar.png,.src-avatar.png}`; uno puede borrar o enviar el archivo del otro.
  `open(work, "wb")` sigue enlaces dentro de la caché del propio usuario.
- **Solución**: `state.locked_file(cache/.lock-avatar)` y temporales con `mkstemp`.
- **Aceptación**: dos `avatar set` en paralelo con un busctl falso → uno `busy` o ambos coherentes.

#### L11 — Empaquetado: avisos de desinstalación incompletos y dependencias opcionales
- **Estado**: Confirmado por lectura.
- **Ubicación**: `packaging/arch/sumi-sddm.install:13-23`; `packaging/arch/PKGBUILD:35-37`.
- **Descripción**: `pre_remove` sólo busca `Current=sumi` en `/etc/sddm.conf` (no en `sddm.conf.d`). Tras
  desinstalar quedan `theme.conf.user` y `backgrounds/` (archivos sin dueño) en `/usr/share/sddm/themes/sumi`: si
  Sumi seguía activo, SDDM encuentra un directorio sin `metadata.desktop` y usa su tema interno (se puede iniciar
  sesión, pero el aviso no lo dice con claridad). El avatar necesita AccountsService, que no figura en
  `optdepends`.
- **Solución**: `pre_remove` usando la lógica de `effective_theme` (o `sumi-sddm-helper status --json`);
  `optdepends=('accountsservice: avatar on the login screen' …)`.
- **Aceptación**: `namcap` limpio; prueba de `test_packaging.py` que comprueba `optdepends`.

#### L12 — Sin mecanismo de migración del esquema
- **Estado**: Potencial (riesgo futuro).
- **Ubicación**: `tools/sumiconf/schema.py:100-106`; `system/sumi-sddm-helper:434-438`.
- **Descripción**: el esquema tiene `version`, pero no hay migraciones. Si una versión futura quita o renombra una
  clave, la lectura estricta rechaza el `theme.conf.user` del usuario («clave desconocida»): el editor queda
  `broken` y el helper rechaza `apply` hasta editar a mano. El greeter, tolerante, ignora la clave.
- **Solución**: política escrita (las claves no se borran: se marcan `deprecated` y se ignoran con aviso) y una
  tabla de renombres aplicada al leer.
- **Aceptación**: fixture con una clave obsoleta → `config show` responde con aviso, no con error.

#### L13 — Herramientas de integración desactualizadas
- **Estado**: Confirmado.
- **Ubicación**: `integration/sumi-shell/deliver.py:41-42,357`; `integration/sumi-shell/README.md:21,32`.
- **Descripción**: `deliver.py` apunta a `~/Projects/dotfiles/quickshell/sumi` (no existe) y a
  `~/Projects/Quickshell`; Sumi Shell vive ahora en `~/Projects/Sumi-Shell`. La copia de referencia de
  `SddmTheme.qml` difiere en 4 líneas de la de Sumi Shell (comparación de sólo lectura).
- **Impacto**: mantenimiento; ejecutar la herramienta tal cual fallaría o escribiría en rutas equivocadas
  (su modo por defecto es de sólo lectura).
- **Solución**: actualizar rutas o marcar la herramienta como histórica; sincronizar la copia de referencia.

### Informational

| # | Ubicación | Observación | Sugerencia |
|---|---|---|---|
| I1 | — | No existen completions de shell (§5) | Opción A de §5 |
| I2 | `tools/sumiconf/avatar.py:26-30` | `SUMI_SDDM_BUSCTL_TEST` se respeta también en la copia instalada (mismo UID: no escala) | Limitarlo a `kind() == "checkout"`, como `SUMI_SDDM_HELPER` |
| I3 | `tools/sumi-sddm:519`; `integration/sumi-shell/deliver.py:357` | `assert` como control de seguridad (desaparece con `-O`; los lanzadores no lo usan) | `if …: raise` |
| I4 | `tools/sumiconf/image.py:116-132` | Las imágenes se validan por cabecera; las decodifica Qt en el greeter como `sddm` (en la prueba previa, con `no_new_privs`) | Aceptable; documentar el modelo |
| I5 | `tools/sumi-sddm:271-275,265-266` | `config get` en texto imprime `True`/`1.0` (repr de Python), no `true`/`1` | `to_ini()` en modo texto |
| I6 | `tools/sumi-sddm:382-398` | `$VISUAL` definido pero inexistente no cae a `$EDITOR`; no se mira `TERM=dumb` | Documentar o caer a `$EDITOR` |
| I7 | `system/sumi-sddm-helper:412` | `"format": true` se acepta (`True == 1`) | `type(h["format"]) is int` |
| I8 | `system/sumi-sddm-helper:76-89` | `verify_own_code` no revisa `__pycache__` (no hay ninguno instalado y `-B` impide crearlo; sólo root podría) | Rechazar si existe `__pycache__` |
| I9 | `theme/sumi/components/` | El greeter no muestra ni permite cambiar la distribución de teclado (`keyboard.layouts`) | Indicador opcional |
| I10 | `editor/sumi_sddm_editor/backend.py:579-584` | `shutdown()` espera hasta 2 s por proceso en el hilo gráfico | Aceptable al salir |
| I11 | `theme/sumi/components/Avatar.qml:69`; `Style.qml:37-38` | URL `file://` + ruta sin codificar: `#` o `?` en la ruta la rompen | `Qt.resolvedUrl`/codificar |
| I12 | `editor/sumi_sddm_editor/ChoiceBox.qml:74` | `root.Window` sin `import QtQuick.Window` (aviso de qmllint; sin aviso en ejecución) | Añadir el import |

### Controles verificados (sin hallazgo)

- Ninguna invocación con shell en todo el proyecto; todos los subprocesos con `argv` y rutas absolutas en root.
- polkit: `auth_admin` cada vez, sólo sesión activa local, `exec.path` fijo.
- El helper no confía en la CLI: revalida, no abre archivos del usuario y comprueba imágenes por contenido.
- Escrituras root atómicas (temporal en el mismo directorio, `fsync`, `rename`, `fsync` del directorio), sin seguir
  enlaces, conservando modo y dueño de `/etc/sddm.conf`; verificación posterior (`effective_theme`, hashes).
- Interrupción de `install_user_files`: el orden (imagen nueva → conf → borrar imagen vieja) deja siempre un estado
  cargable; además hay respaldo previo.
- Bloqueos: `flock` en el helper (no bloqueante, `busy`), en la configuración del usuario (con `--expect`), en la
  vista previa y en `try`. Concurrencia comprobada (§6.3).
- La contraseña no se registra, no se copia y se borra con su historial de deshacer; el registro del tema sólo lleva
  recuentos; `system log` no saca nombres.
- El greeter degrada: imagen ausente → tinta generada; fuente ausente → la del sistema; config inválida → defectos
  (`test_invalid_config_falls_back`); sin backend → mensaje; `manualUser=never` no puede bloquear el acceso
  (`test_manual_never_cannot_lock_out`). La configuración del usuario no puede romper el QML: pasa por la lectura
  tolerante y, antes de aplicarse, por la prueba previa.
- Recuperación desde TTY documentada y empaquetada (`RECUPERACION.md`), independiente de la CLI y de la GUI.
- El tema y la CLI funcionan sin Sumi Shell; el editor es un paquete aparte.

---

## 8. Pruebas adicionales propuestas

| Tipo | Prueba | Dónde |
|---|---|---|
| Regresión | M1: `state.json` dañado / `save_state` con `OSError` en `apply`, `reset`, `rollback` | `test_helper.py` |
| Regresión | M2: cadena `apply A,B,C → rollback ×2` | `test_helper.py` |
| Unitaria | M3: `probe.judge` con avisos de `Avatar.qml` y `Background.qml` frente a `TypeError` | `test_helper.py` o nuevo `test_probe.py` |
| Entradas inválidas | Enteros enormes, `NaN`/`inf`, BOM, CRLF, claves repetidas con mayúsculas, 64 KiB exactos | `test_config.py`, `test_helper.py` |
| Fuzzing | Generador de cabeceras y conf aleatorias contra `read_package` (raíz falsa) y contra `ini.parse` (invariante: o `ConfigError` o un dict válido; nunca otra excepción) | nuevo `test_fuzz.py` (con semilla fija y tiempo acotado) |
| Concurrencia | `config set` paralelos (ya probado a mano), `avatar set` paralelos, `preview` + `config set`, dos `system apply` (segundo `busy`) | `test_contract.py`, `test_helper.py` |
| Permisos | Tema escribible por el grupo, `/var/lib/sumi-sddm` 0755, `/etc/sddm.conf` de otro dueño (ya parcialmente cubierto) | `test_helper.py` |
| Recuperación | Interrupción (SIGKILL) del helper en cada paso de `apply` con un greeter falso lento; el tema debe quedar cargable y `rollback` funcionar | `test_helper.py` |
| Contrato | Toda salida con `--json` y salida ≠2 es JSON válido (recorriendo todas las órdenes con entradas rotas) | `test_contract.py` |
| Compatibilidad | Greeter con `QT_QUICK_BACKEND=software` y `rhi`, 1/2/3 pantallas, escalas 0.5–2, retrato | ampliar `cmd_check` |
| Greeter | Respuesta tardía tras `authTimeout` (L7); una pantalla no primaria (L8) | `tst_greeter.qml` |
| Paquete | `makepkg` en un temporal + `namcap`; instalación/actualización/desinstalación en contenedor | CI o VM |
| **Autenticación real (VM)** | Ver matriz siguiente | VM desechable |

Matriz de autenticación real (sólo en VM, nunca en el anfitrión; el `--test-mode` **no** prueba PAM ni el daemon):

| Caso | X11 | Wayland | Criterio |
|---|---|---|---|
| Contraseña correcta / incorrecta ×5 (con `pam_faillock`) | ✓ | ✓ | mensaje correcto, campo vacío, sin bloqueo de la UI |
| Usuario sin contraseña (`needsPassword=false`) | ✓ | ✓ | botón Log In |
| Varios usuarios, último usuario recordado, entrada manual | ✓ | ✓ | |
| Sesión X11 y Wayland elegidas desde el selector | ✓ | ✓ | arranca la elegida |
| Bloq Mayús, teclado sin ratón, Tab/Shift-Tab | ✓ | ✓ | |
| Lector de huellas o PAM lento (L7) | ✓ | — | sin doble envío |
| Usuario B con avatar ilegible (M3) | ✓ | — | `system probe` |
| Wallpaper borrado o corrupto tras aplicar, fuente ausente | ✓ | ✓ | se puede iniciar sesión |
| 2 monitores, `multiMonitor=primary` (L8) | ✓ | ✓ | formulario visible |
| Sesión sin agente de polkit + `system apply` (L3) | ✓ | — | mensaje correcto |
| GDM activo con SDDM instalado (L6) | ✓ | — | `activate` avisa |
| Desinstalar con Sumi activo (L11) | ✓ | — | SDDM usa su tema interno; se inicia sesión |

---

## 9. Plan de corrección por fases

Cada fase termina con: suites Python y QML verdes, `gen --check`, `qmllint` limpio y, si toca el helper o el tema,
`cmd_check` completo. Ninguna fase cambia el contrato `api 1` de forma incompatible ni la identidad visual.

| Fase | Contenido | Riesgo | Requiere |
|---|---|---|---|
| **A — Robustez del contrato** | L1 (excepciones → JSON, código `internal`/`timeout`), L2 (`system status` tolerante), L3 (mensaje sin agente), I7, I2, I3 | Bajo | Nada nuevo |
| **B — Helper: atomicidad y respaldos** | M1 (fallar antes de escribir; contabilidad best-effort tras el commit), L4 (UTC + contador), L5 (conservar el respaldo de activación) | Medio (root) | Batería del helper ampliada (§8) |
| **C — Semántica de `rollback`** | M2 | Medio | **Decisión del autor**: deshacer en cadena (recomendado) o alternar |
| **D — Prueba previa y greeter** | M3 (avisos no esenciales), L7, L8, I11 | Medio (toca lo que ve la pantalla de inicio) | Reproducción en VM antes y después; nuevo paquete e instalación por el autor |
| **E — Empaquetado y entorno** | L6 (`sddmActive`), L11, L12 (política de esquema), L9, L10, L13 | Bajo | — |
| **F — Completions** | §5 opción A, con prueba de sincronía y empaquetado | Bajo | Elegir shells (bash, zsh, fish) |
| **G — Validación real** | Matriz de autenticación en VM | — | VM X11/Wayland |

Orden recomendado: A → B → C → D → E → F, con G en paralelo a D.
