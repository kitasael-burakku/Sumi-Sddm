# Sumi-SDDM — Block 1.1: revisión del endurecimiento transaccional

| | |
|---|---|
| Fecha | 2026-11-29 |
| Base | `0.6.5` (`83c2467`) + bloque 1 sin commit (`docs/audits/STABILITY-SECURITY-BLOCK1-2026-11-29.md`) |
| Alcance | Revisión focalizada del bloque 1: durabilidad, timeout y procesos privilegiados, integridad del historial, seguridad del código nuevo, límite de almacenamiento, compatibilidad, paquete de prueba |
| Restricciones respetadas | Sin sudo/pkexec, sin tocar el sistema ni la configuración aplicada (`~/.config/sumi-sddm/theme.conf.user` sin modificar desde el 2026-11-28 10:39), sin reiniciar SDDM, sin commits, sin cambios visuales, sin fases D–G, sin subir la versión pública, sin instalar nada |

Leyenda: **Confirmado** (reproducido con una prueba que fallaba o con lectura sin ambigüedad del código) ·
**Descartado** (revisado; no es un problema, con el motivo) · **Pendiente en VM** (sólo se puede comprobar con root,
pkexec, SDDM y pérdida de energía reales).

---

## 1. Resumen

La revisión confirmó **8 problemas** en el código del bloque 1 (más una limpieza informativa, C9). Ninguno es una
vulnerabilidad ni rompe el contrato; todos son de robustez, durabilidad o limpieza. Están corregidos con cambios focalizados, cada uno con su
prueba de regresión:

| # | Problema | Severidad | Estado |
|---|---|---|---|
| C1 | La CLI abandonaba al helper root tras el timeout; el helper, al no poder escribir la respuesta, registraba `ok` y después `error:io` | Medium | Corregido |
| C2 | Los `unlink` del tema (imagen sobrante) no eran durables antes de borrar el diario | Low | Corregido |
| C3 | La entrada de `/var/lib/sumi-sddm` en `/var/lib` no se sincronizaba en la primera operación | Low | Corregido |
| C4 | Repetir una migración interrumpida duplicaba las instantáneas `legacy-*` | Low | Corregido |
| C5 | Repetir un `ensure_current` interrumpido duplicaba la instantánea `baseline`/`external` | Low | Corregido |
| C6 | La recuperación escribía en el tema sin `check_theme` (defensa en profundidad) | Low | Corregido |
| C7 | El diario no validaba los estados que lleva; uno corrupto pero con JSON válido producía un `state.json` inválido | Low | Corregido |
| C8 | La poda podía ejecutarse con un diario pendiente | Low | Corregido |
| C9 | Los temporales de una escritura cortada (`.*.sumi-tmp`, `work/incoming-*`) no se limpiaban nunca | Informational | Corregido |

Además se implementó el **límite doble aprobado** (32 instantáneas y 512 MiB de bloques únicos).

Pruebas: **246 Python** (antes 229; `test_helper.py` de 54 a 71) y **57 QML**, todas verdes; `gen --check` OK;
`qmllint` del tema sin avisos. Paquete de prueba `0.6.5-0.1` construido con `makepkg` (sus `check()` pasan), sin
instalar.

---

## 2. Durabilidad de las transacciones

### 2.1 Atomicidad frente a durabilidad

- **Atomicidad** (un lector ve el archivo viejo o el nuevo, nunca uno a medias): `write_atomic` (temporal en el
  mismo directorio + `rename`) y `write_new` (temporal + `link`, que además nunca sobrescribe). Correcto desde el
  bloque 1.
- **Durabilidad** (lo escrito sobrevive a un corte de energía): exige `fsync` del archivo **y** del directorio que
  contiene la entrada nueva, renombrada o borrada. Los archivos ya se sincronizaban; la revisión encontró dos
  operaciones de directorio sin sincronizar (C2, C3) y endureció una tercera.
- La garantía final depende de que el disco respete los vaciados de caché (`fsync`). Eso queda fuera del alcance del
  programa y se comprueba en la VM (§11).

### 2.2 Hallazgos

- **C2 (confirmado por lectura y por prueba de orden).** `install_user_files` borra los `user.*` que sobran (p. ej.
  `user.png` al pasar a una configuración sin imagen), pero no sincronizaba el directorio. El diario se borraba
  después (con `fsync` de `STATE`), así que, tras un corte, podía desaparecer el diario y reaparecer la imagen
  borrada. Consecuencia: un tema distinto del registrado sin diario que lo explique (la siguiente operación lo
  habría guardado como `external`, sin pérdida). **Corrección:** `fsync` de cada directorio con un borrado antes
  de devolver, y del tema al crear `backgrounds/`. Prueba: `Durability.test_removed_files_are_durable_before_the_journal_goes`,
  que comprueba que el `fsync` de `backgrounds/` ocurre antes que el borrado del diario.
- **C3 (confirmado por lectura).** La primera vez se crea `/var/lib/sumi-sddm` con `mkdir(parents=True)`. Los
  `fsync` posteriores sincronizan su contenido, pero no su entrada en `/var/lib`: un corte en la primera operación
  podía perder todo el estado con el tema ya cambiado. **Corrección:** `fsync` del padre al crearlo; lo mismo en
  `private_dir` para `history/`, `blobs/` y `work/`. Prueba: `Durability.test_new_directories_are_made_durable`.
- **Descartado:** `history/` y `blobs/` recién creados. Su entrada en `STATE` ya quedaba cubierta, porque antes de
  cambiar el tema siempre se sincroniza `STATE` al escribir el diario. Aun así ahora se sincronizan
  explícitamente, para no depender de ese orden incidental.

### 2.3 Orden de persistencia (después de la revisión)

| Paso | Escritura | Sincronización |
|---|---|---|
| 0 | `mkdir` de `/var/lib/sumi-sddm`, `history/`, `blobs/` (si faltan) | `fsync` del padre |
| 1 | bloques nuevos `blobs/<sha256>` | archivo + `blobs/` |
| 2 | instantánea nueva `history/<id>.json` | archivo + `history/` |
| 3 | `transaction.json` | archivo + `STATE` |
| 4 | `state.json` = después | archivo + `STATE` |
| 5 | **commit**: imágenes → `theme.conf.user` → borrar sobrantes (o `/etc/sddm.conf`) | archivo + su directorio; tras los borrados, `fsync` de su directorio |
| 6 | borrar `transaction.json` | `STATE` |
| 7 | poda (si no hay diario) y bloques sin referencia | `history/`, `blobs/` |

### 2.4 Cortes en cada etapa

| Corte durante | Qué queda en disco | Qué hace la siguiente operación root |
|---|---|---|
| precondiciones o prueba previa | nada nuevo (salvo un temporal) | barre temporales (C9) |
| pasos 1–2 | bloques/instantánea sin referencia | nada; la poda los quita (huérfanos inofensivos) |
| paso 3 (antes de terminar el diario) | diario ausente o no renombrado (atómico) | como el anterior |
| paso 4 | diario + estado antes **o** después (atómico) | `recover`: el tema es «antes» → `reverted`; borra la instantánea creada |
| paso 5 | tema antes, a medias o después | `completed` / `reverted` (repone desde los bloques) / `kept` |
| paso 6 | diario con el tema ya «después» | `completed` |
| paso 7 | historial podado en parte | nada: la siguiente poda continúa |
| recuperación | ver §2.5 | se repite (idempotente) |
| migración | `state.json` aún en formato 1 + instantáneas `legacy-*` parciales | migra de nuevo **reutilizando** lo importado (C4) |
| `ensure_current` | instantánea `baseline`/`external` sin estado que la apunte | la **reutiliza** (C5) |

### 2.5 Idempotencia de la recuperación

`recover_pending` decide siempre comparando los hashes reales del tema (y de `sddm.conf`) con el antes y el después
del diario, nunca según lo que hizo la vez anterior. Sus escrituras (reponer el tema, guardar el estado, borrar las
instantáneas creadas, borrar el diario) son repetibles. Probado con dos cortes **dentro** de la recuperación:

- `RecoveryAgain.test_recovery_cut_while_restoring_then_repeated`: corte al reponer `user.png` → otra ejecución
  → `reverted`, todo igual que antes del `apply` cortado;
- `RecoveryAgain.test_recovery_cut_after_saving_the_state_then_repeated`: corte entre guardar el estado y borrar
  el diario → otra ejecución → `reverted`, sin la instantánea del `apply` cortado.

Un fallo de E/S durante la recuperación (no un corte) detiene el verbo con `io` y conserva el diario para el
siguiente intento.

---

## 3. Timeout y procesos privilegiados

### 3.1 Problema confirmado (C1)

Con el bloque 1, cuando pasaban 600 s (p. ej. el diálogo de polkit abierto mucho tiempo y luego aceptado, o un
helper lento):

1. la CLI intentaba matar a pkexec. Si el helper ya corría como root, `kill()` daba EPERM y la CLI se rendía a los
   5 s respondiendo `timeout`, «puede seguir trabajando»;
2. el helper terminaba su trabajo (correcto y registrado), pero al escribir la respuesta en una tubería ya cerrada
   recibía `BrokenPipeError` (un `OSError`). `main` lo trataba como error de la operación: registraba
   `error:io` después del `ok`, intentaba escribir de nuevo y moría con un traceback.

Consecuencias: la GUI recibía un resultado desconocido aunque se podía saber el cierto, y el registro se
contradecía. Las operaciones incompatibles **no** eran posibles: el helper conserva su `flock` hasta salir y
cualquier otra recibe `busy` (verificado con dos procesos reales en `Transactions.test_concurrent_operations_one_wins`).

### 3.2 Solución (compatible con la API 1)

- **CLI (`run_helper`).** pkexec es setuid: mientras espera la contraseña, su uid real es el del usuario y la
  señal llega; en cuanto ejecuta el helper, todos sus uid son 0 y `kill()` da EPERM. Por tanto, con el pkexec real:
  - si se pudo parar: el helper no llegó a empezar → `code: "timeout"`, `outcome: "notStarted"`, «nothing changed»;
  - si no: el helper ya trabaja como root → **se espera su respuesta** hasta `HELPER_GRACE` = 900 s más. Su trabajo
    está acotado (prueba previa de pocos minutos en el peor caso, escrituras locales) y se devuelve el resultado
    cierto;
  - sólo si ni así responde: `code: "timeout"`, `outcome: "unknown"`, `helperRunning: true`, sin decir «nada
    cambió».
- **Helper (`emit`).** Una respuesta que no se puede entregar ya no se convierte en error: la operación está hecha y
  registrada, y `status` la verá. Prueba: `OutputFailure.test_a_closed_pipe_does_not_turn_success_into_error`
  (salida 0, registro con `apply ok` y sin `error`).
- Pruebas de la CLI: `CliTimeout.test_stoppable_launcher_means_not_started`,
  `test_helper_already_root_is_waited_for` y `test_helper_still_running_is_unknown_not_failed`.

`code` sigue siendo `timeout` (documentado en el bloque 1); `outcome` y `helperRunning` son campos nuevos,
documentados en `docs/CLI-JSON.md`.

**Limitación:** la deducción «se pudo parar ⇒ no empezó» sólo vale con el pkexec setuid real. Con el pkexec falso
de las pruebas del repositorio (no setuid), la CLI sólo afirma `notStarted` si `argv[0]` es el lanzador
configurado, y la prueba lo simula. En la VM hay que comprobarlo con pkexec real (§11).

---

## 4. Integridad del historial

| Revisión | Resultado |
|---|---|
| Referencias instantánea → padre | Validadas sintácticamente (`ID_RE`); un padre dañado o ausente detiene `rollback` sin cambios (pruebas del bloque 1) |
| Cursor → instantánea | `state.json` validado por `valid_state` (formato, `seq`, `cursor`, `activateBlob`); el diario usa ahora la misma validación (C7) |
| Instantánea → bloques | `SHA_RE` en el manifiesto, `get_blob` comprueba el hash al leer; uno ausente detiene `rollback` sin cambios |
| Diario corrupto + tema a medias | El diario se aparta (`quarantined`) y el tema a medias se guarda como `external` en la siguiente operación: no se pierde (`RecoveryAgain.test_corrupt_journal_with_a_partial_theme`). Un diario con JSON válido pero estados inválidos también se aparta (`test_journal_with_an_invalid_state_is_quarantined`) |
| Poda de antepasados y ramas | Orden: ramas abandonadas y registros de `sddm.conf` (de más viejo a más nuevo), después los antepasados más antiguos; nunca el cursor (pruebas del bloque 1 y `StorageBudget`) |
| Estados necesarios para una recuperación pendiente | **C8:** si quedaba el diario (no se pudo borrar), la poda se ejecutaba igual. Ahora no se poda nada con un diario pendiente y se avisa; la siguiente operación recupera y entonces poda (`StorageBudget.test_nothing_is_pruned_while_a_transaction_is_pending`) |
| Migración interrumpida y repetida | **C4:** se duplicaba. Ahora reutiliza las instantáneas con el mismo `origin`, padre y contenido (`RecoveryAgain.test_interrupted_migration_is_not_duplicated`: 3 orígenes, ninguno repetido) |
| `ensure_current` interrumpido | **C5:** se duplicaba la `baseline`. Ahora se reutiliza (`test_interrupted_baseline_is_not_duplicated`) |

---

## 5. Seguridad del código nuevo

| Tema | Revisión | Resultado |
|---|---|---|
| Permisos y propietarios | `private_dir` exige dueño root y modo 0700 en `history/`, `blobs/` y `work/`; archivos creados con 0600 y `chown 0:0`; toda lectura con `read_regular` (dueño, regular, `O_NOFOLLOW`, límite de tamaño) | Descartado |
| Enlaces simbólicos | Lecturas con `O_NOFOLLOW`; `write_atomic` se niega a escribir a través de un enlace; `link`/`rename` actúan sobre la entrada, no sobre el destino; la poda y el barrido no siguen enlaces | Descartado |
| Hardlinks | Crear una entrada en `/var/lib/sumi-sddm` (0700) o en el tema (root 0755) exige ser root; enlazar *desde* el estado exige atravesarlo (0700). `read_regular` no comprueba `st_nlink`, pero sin acceso de escritura no hay vector | Descartado |
| Carreras | Todo verbo que escribe va bajo `flock` exclusivo no bloqueante; `status` sólo lee. La recuperación, el barrido y la poda corren con el bloqueo tomado | Descartado |
| Hashes e identificadores | Lo que acaba en una ruta (`created`, ids de poda, nombres de bloque) se valida con `ID_RE`/`SHA_RE`; las rutas del tema, con `REL_RE` (sin `..`, nombres fijos), también en el diario y en los manifiestos | Descartado |
| Límites | Manifiesto 1 MiB, estado 1 MiB, diario 4 MiB, bloques 40 MiB, manifiesto legado 1 MiB; almacenamiento acotado por §6 | Descartado |
| Datos sensibles en excepciones | Mensajes con tipos de excepción, `strerror`, rutas del sistema e ids; la red final sólo da el tipo. Los mensajes de `ConfigError` pueden nombrar claves de la configuración del tema (no son credenciales). La traza va a stderr, que la CLI no muestra si hay JSON | Descartado |
| Validación de JSON y tipos | Instantáneas y diario validados campo a campo; **C7:** los estados dentro del diario no se validaban → ahora `valid_state` | Corregido |
| Operaciones en la recuperación | **C6:** reponía el tema sin `check_theme`. Ahora leer es seguro y escribir exige que el tema pase `check_theme`; si no, `kept` y no se toca (`test_recovery_never_writes_into_an_unsafe_theme`). `deactivate TEMA` sigue disponible aunque el tema esté mal | Corregido |
| Barrido de temporales (C9, nuevo) | Sólo archivos regulares propios con el patrón `^\..+\.sumi-tmp$` (o `incoming-*` en `work/`) en los directorios fijos del helper, con el bloqueo tomado. Un archivo que no empieza por «.» no se toca (`test_temporaries_left_by_a_cut_are_swept`) | Revisado |

El `import strict` sin usar del helper ya estaba en 0.6.5.

---

## 6. Límite de almacenamiento

**Diseño implementado** (`prune` en el helper):

- Dos límites: `HISTORY_KEEP = 32` instantáneas y `HISTORY_BUDGET = 512 MiB` de **bloques únicos**. Cuenta el
  tamaño de la unión de los bloques referenciados por las instantáneas que se conservan, más `activateBlob`: un
  wallpaper compartido por diez instantáneas cuenta una vez.
- Se poda mientras se supere cualquiera de los dos, en este orden: ramas abandonadas y registros de `sddm.conf` (de
  más viejo a más nuevo), después los antepasados más antiguos de la cadena del cursor.
- **Protegidos siempre:** el cursor (el estado activo) y sus bloques, `activateBlob`, `sddm.conf.original` (un
  archivo aparte, fuera de la cuenta, de unos pocos KiB) y todo mientras haya un diario pendiente (no se poda).
- Si lo protegido ya supera el presupuesto, no se borra: se avisa en `warnings` («the history uses N MiB, over its
  512 MiB budget, and the rest is protected…»).
- `backups/` de 0.6.5 no cuenta ni se borra.
- Con instantáneas ilegibles no se limpian bloques (no se sabe cuáles usan) y se avisa.

**Espacio adicional durante una transacción** (documentado en `docs/RECUPERACION.md`):

- Sistema de archivos del tema: el tamaño de los archivos nuevos (como mucho un wallpaper de 40 MiB y la
  configuración), porque cada uno se escribe en un temporal junto al original.
- Sistema de archivos de `/var/lib/sumi-sddm`: los bloques nuevos (otros 40 MiB como mucho) y, antes, durante la
  comprobación de la imagen, una copia temporal suya que se borra a continuación.
- El helper exige ese espacio más 1 MiB en cada uno antes de escribir nada.
- Tras la poda, el historial vuelve a ≤ 512 MiB (o avisa). En el peor caso, el pico es el presupuesto más un
  wallpaper.

Pruebas: `StorageBudget.test_budget_counts_unique_blocks` (cinco wallpapers distintos se podan hasta caber; el
mismo wallpaper seis veces apenas poda), `test_protected_data_over_budget_is_reported_not_deleted` (presupuesto de
1 byte: aviso, estado activo intacto, `deactivate` byte a byte) y `test_nothing_is_pruned_while_a_transaction_is_pending`.

---

## 7. Compatibilidad con los consumidores de la API 1

Consumidores revisados: el backend del editor (`editor/sumi_sddm_editor/backend.py`) y su QML (`SystemPanel.qml`),
Sumi Shell (`~/Projects/Sumi-Shell/sumi/services/SddmTheme.qml` y `components/SddmSystemPanel.qml`, sólo lectura,
sin modificar), la copia de referencia `integration/sumi-shell/services/SddmTheme.qml` y la propia CLI como
cliente del helper.

| Campo | Editor | Sumi Shell | Riesgo |
|---|---|---|---|
| `inSync: null` | `inSync === true` → «no aplicado»; con la configuración rota el editor ya está en estado `broken` por `config show` | `!sy.inSync` → «Your latest changes aren't on the login screen yet»: impreciso con una configuración rota (la sección de configuración ya muestra el error) | Bajo; sin fallos |
| `internal` | mensaje en inglés (`message`) | `_msg(doc)` → `message` | Ninguno |
| `timeout` | mensaje; `notStarted` dice «nothing changed», `unknown` no | igual (`message`) | Ninguno |
| `reason` (en `denied`) | `noAgent`/`notAuthorized` → error con su mensaje; `cancelled` → aviso | **todo `denied` → «Authentication cancelled · nothing changed»**: impreciso para `noAgent` (lo era también antes del bloque 1, que no los distinguía) | Pendiente en Sumi Shell (otro repositorio; requiere aprobación) |
| `incomplete` / `reverted` | `code: io` → error con `message` específico | igual | Ninguno |
| `recovered` / `warnings` / `pruned` | se ignoran (campos extra) | se ignoran | Ninguno; la CLI los muestra en modo texto |
| `outcome` / `helperRunning` | campos extra; el mensaje basta | igual | Ninguno |

Ningún consumidor hace un `switch` cerrado sobre `code` ni rechaza campos desconocidos: todo lo nuevo es aditivo.

---

## 8. Cambios del bloque 1.1

| Archivo | Cambio |
|---|---|
| `system/sumi-sddm-helper` | `fsync` de directorios nuevos y tras borrados; `emit()` tolerante a tubería cerrada; `valid_state` común (estado y diario); recuperación con `check_theme` y lectura tolerante; `ensure_current` y migración idempotentes; poda doble (número + presupuesto de bloques únicos), sin poda con diario pendiente; barrido de temporales |
| `tools/sumi-sddm` | `run_helper`: parar sólo si se puede, esperar al helper root (`HELPER_GRACE`), `outcome`/`helperRunning`; en modo texto, notas de `recovered` y `warnings` |
| `tests/py/test_helper.py` | 17 pruebas nuevas (`Durability`, `RecoveryAgain`, `StorageBudget`, `OutputFailure`, `CliTimeout`); las que simulaban un diario imborrable parchean el método en vez de crear subclases de `Path`; `tearDown` suelta el módulo cargado en el proceso |
| `docs/CLI-JSON.md` | `timeout` con `outcome`/`helperRunning`; `pruned` con el límite doble |
| `docs/RECUPERACION.md` | Límite doble y espacio necesario durante una transacción |

El editor, el greeter, el empaquetado oficial (`packaging/arch/`), el esquema y `VERSION` no cambian en 1.1.

---

## 9. Resultados de pruebas

| Suite | Bloque 1 | Bloque 1.1 |
|---|---|---|
| Python (`unittest discover -s tests/py`, offscreen) | 229 OK | **246 OK** (125,7 s) |
| — `test_helper.py` | 54 | 71 |
| QML (`qmltestrunner`, software) | 57 | **57** |
| `gen --check` | OK | OK |
| `qmllint` del tema | 0 avisos | 0 avisos |
| `check()` de `makepkg` (paquete de prueba) | — | `gen` OK, 71 + 14 + 39 OK |
| `namcap` | — | los mismos avisos que el paquete estable 0.6.5-1 (módulo privado `sumiconf`, dependencias declaradas) |

**Artefacto del arnés (no del producto).** En la suite completa aparece al cerrar el intérprete:
`ResourceWarning: gc: 35 uncollectable objects at shutdown` (tipos, descriptores y tuplas). No afecta a ninguna
aserción. Sólo aparece cuando las 71 pruebas del helper corren en el mismo proceso que `test_editor_ui` (PySide6):
cada grupo de clases nuevas con `test_editor_ui` sale limpio, y también las clases del bloque 1 juntas. No se
debe a las subclases de `Path` (se eliminaron sin efecto) ni a no soltar los módulos (`tearDown` con `gc.collect()`,
sin efecto). Parece una interacción del orden de finalización de PySide6 con los muchos módulos cargados en el
proceso. Queda anotado para investigarlo aparte (p. ej. ejecutando `test_editor_ui` en su propio proceso).

---

## 10. Paquete de prueba

**Construido** (sin root, sin instalar) en `build/test-block1.1/` (ignorado por git), con un PKGBUILD derivado del
oficial. El oficial no se modifica.

| | |
|---|---|
| Versión | `0.6.5-0.1`: `pkgver` igual a `VERSION`; `pkgrel=0.1` **por debajo** de `0.6.5-1` a propósito (`vercmp` = -1). pacman lo trata como una bajada de versión y reinstalar el estable es una actualización limpia |
| Identificación | `pkgdesc` termina en `[TEST BUILD stability-block1.1, not for production]`; `/usr/share/doc/sumi-sddm/TEST-BUILD` con el bloque, la base `83c2467` y el prefijo sha256 del diff del árbol (`cc8834b9783e9315`, comprobado igual al árbol actual) |
| Contenido | El helper y la CLI del paquete son idénticos (`cmp`) a los del árbol |
| `sumi-sddm-0.6.5-0.1-any.pkg.tar.zst` | `ffe8eee1f7e323e3eaf915e1193e0b243ddaa6efa3fafd4f5515784b0568e76c` |
| `sumi-sddm-editor-0.6.5-0.1-any.pkg.tar.zst` | `4656e60db9264ca1796150eff66d2394caa0701ff24d0c9749bbadd12b7f321b` |

Reconstrucción:

```sh
cd ~/Projects/Sumi-SDDM/build/test-block1.1
PKGDEST=$PWD BUILDDIR=$PWD/work SRCDEST=$PWD makepkg -f
```

### Plan de validación en QEMU (antes que en el anfitrión)

Preparación (una vez):

1. VM Arch/CachyOS con SDDM activo (`display-manager.service` → `sddm.service`), un tema distinto (p. ej.
   `breeze` o `maya`), Hyprland o Plasma con agente de polkit, y un segundo usuario.
2. Instalar el **estable** `build/pkg-0.6.5/sumi-sddm-0.6.5-1-any.pkg.tar.zst` (+ editor), aplicar una
   configuración con wallpaper, hacer 2–3 `system apply` distintos y `system activate`, para que haya respaldos
   reales de 0.6.5 en `/var/lib/sumi-sddm/backups/`.
3. **Instantánea de la VM** (`virsh snapshot-create-as <vm> pre-block1.1` o `qemu-img snapshot -c`).

Validación del paquete de prueba (en la VM):

| # | Paso | Esperado |
|---|---|---|
| 1 | `sudo tar -C /var/lib -cf /root/sumi-state-065.tar sumi-sddm` | copia del estado antiguo |
| 2 | `sudo pacman -U sumi-sddm-0.6.5-0.1-any.pkg.tar.zst sumi-sddm-editor-0.6.5-0.1-any.pkg.tar.zst` | aviso de bajada de versión; `pacman -Qi sumi-sddm` muestra la descripción TEST; existe `/usr/share/doc/sumi-sddm/TEST-BUILD` |
| 3 | `sumi-sddm system status --json` (sin root) | igual que antes; `inSync: true` |
| 4 | `sumi-sddm system probe` (pkexec) | migra: `sudo cat /var/lib/sumi-sddm/state.json` con `format: 2`, `migrated.imported` = los respaldos, `skipped` vacío; existen `history/`, `blobs/` y `sddm.conf.original`; `backups/` idéntico a la copia del paso 1. **Errata (bloque 1.2, H2):** `probe` no migra; la migración ocurre en la primera operación que prepara el estado (`apply`, aunque responda `changed: false`, `reset`, `rollback`, `activate` o `deactivate`). Las comprobaciones de este paso van después del paso 5 |
| 5 | `system apply` sin cambios | `changed: false` |
| 6 | Cambiar algo, `system apply`; después `system rollback` ×N | la cadena retrocede un paso cada vez; al final, `missing` sin cambios |
| 7 | `system deactivate` y `system activate` | `/etc/sddm.conf` repuesto byte a byte (comparar con `sddm.conf.original`) |
| 8 | Cerrar el diálogo de polkit (cancelar) en `apply` | `denied` + `cancelled`, nada cambia |
| 9 | Matar el agente de polkit y `system apply` | `denied` + `noAgent` (el editor lo muestra como error) |
| 10 | Dejar el diálogo de polkit abierto más de 10 min | `timeout` + `notStarted`, nada cambia |
| 11 | Corte de energía durante `apply` (`virsh destroy` en mitad de la escritura: wallpaper grande y un bucle de `apply`) | tras arrancar, cualquier verbo root responde `recovered` (`completed`/`reverted`); el tema coincide con `status`; SDDM arranca y se inicia sesión |
| 12 | Reiniciar la VM y llegar a la pantalla de inicio | Sumi con la configuración aplicada; inicio de sesión real correcto |
| 13 | `sumi-sddm system log` | greeter OK |
| 14 | Reinstalar el estable `0.6.5-1` | actualización limpia; el estable sigue funcionando: ignora `history/`, `blobs/` y los campos nuevos de `state.json` (lee `previousTheme`; sin `activateBackup`, su `deactivate` sólo cambia `Current`). Ojo: vuelve a su propio comportamiento, que escribe en `backups/` y lo poda a 8, y su `rollback` alterna |

Vuelta atrás en la VM: restaurar la instantánea `pre-block1.1`. En el anfitrión, **más adelante y con aprobación**:
el mismo paquete sólo después de que la VM pase todos los pasos, con una copia previa de `/var/lib/sumi-sddm` y
`/etc/sddm.conf`.

---

## 11. Pendiente de comprobar en VM

- Durabilidad real ante un corte de energía (paso 11): depende del sistema de archivos y del disco virtual
  (`cache=none`/`writeback`); el programa hace lo que le toca (`fsync` de archivos y directorios).
- Ejecución como root real: dueño 0, `os.access` (siempre verdadero como root salvo en sistemas de solo lectura),
  `chown`, `setpriv`, prueba previa como `sddm`.
- La deducción de pkexec «se pudo parar ⇒ no empezó» con el pkexec setuid real (paso 10).
- Migración de un `/var/lib/sumi-sddm` real de 0.6.5 (paso 4), incluido un respaldo dañado a propósito.
- Convivencia con el estable tras volver a él (paso 14).
- Lo heredado del plan de la auditoría (M3, L7, L8) sigue para la fase D.

---

## 12. Recomendaciones

1. Validar en QEMU con el plan de §10 y adjuntar `state.json`, el registro (`/var/lib/sumi-sddm/log`) y las
   respuestas JSON de cada paso.
2. Si la VM pasa: commit de los bloques 1 y 1.1 (cuando el autor lo autorice), decidir la versión pública y
   construir el paquete definitivo con el PKGBUILD oficial.
3. Sumi Shell: usar `reason` en `denied` (`noAgent`/`notAuthorized` como error) y tratar `inSync: null` como
   «configuración no válida». Es otro repositorio y requiere aprobación; encaja con L13 de la fase E.
4. Investigar aparte el aviso de `gc` al cerrar la suite completa (§9), por ejemplo separando `test_editor_ui` en
   su propio proceso.
