# Sumi-SDDM — Stability & Security Hardening, bloque 1 (fases A, B y C)

| | |
|---|---|
| Fecha | 2026-11-29 |
| Base | `0.6.5`, commit `83c2467` (sin cambio de versión, sin commits) |
| Informe de referencia | `docs/audits/STABILITY-SECURITY-AUDIT-2026-11-29.md` (sin modificar) |
| Alcance | Fase A (manejo de errores: L1, L2, L3, I7), Fase B (integridad transaccional: M1, L4, L5), Fase C (rollback encadenado: M2) |
| Fuera de alcance | Fases D–G (M3, L6–L13, completions, VM). Nada del greeter ni de la identidad visual |
| Restricciones | Sin root, sin pkexec/sudo, sin tocar el sistema ni `~/.config/sumi-sddm` (hash igual antes y después), sin instalar nada, sin dependencias nuevas |

---

## 1. Resumen

- **M1 resuelto.** Una operación del helper ya no puede responder `ok:false` con el tema cambiado sin decirlo.
  Todas las precondiciones (estado legible, historial, permisos, espacio, entrada, prueba previa) se comprueban
  antes de tocar el tema; lo necesario para deshacer se escribe antes (bloques, instantánea, diario, estado nuevo) y
  el último paso es el único que ve el greeter. Si ese paso falla, se repone lo anterior (`reverted`); si ni eso
  se puede, `incomplete` y la siguiente operación lo termina. Las interrupciones (kill, apagón) se recuperan solas.
- **M2 resuelto.** `rollback` sigue una cadena de padres separada de la posición actual (cursor): A → B → C → D da
  C, B, A y luego «no hay estados anteriores» sin escribir nada. No crea instantáneas al volver, así que no puede
  alternar. `apply` tras volver atrás abre una rama; los estados posteriores se conservan.
- **L1, L2, L3, L4, L5 e I7 resueltos.** JSON válido siempre (código `internal` como red final, `timeout` para
  programas que no responden), `system status` útil con una configuración rota, pkexec distingue cancelación,
  denegación, falta de agente y error de ejecución, orden por contador persistente (UTC sólo informativo), y
  `/etc/sddm.conf` original conservado para siempre.
- **Pruebas:** de 193 a **229** pruebas Python (+36) y 57 QML, todas verdes; `gen --check` OK; `qmllint` del tema
  sin avisos.

---

## 2. Cambios por fase

### Fase A — Manejo consistente de errores

| Hallazgo | Cambio | Dónde |
|---|---|---|
| L1.1 enteros enormes | Se cuentan las cifras (sin ceros a la izquierda) **antes** de `int()`; más de 15 → «fuera de rango» como cualquier otro valor grande. `"0"×5000` sigue siendo 0 (válido en claves `allowZero`) | `tools/sumiconf/schema.py` (`strict`, `MAX_INT_DIGITS`) |
| L1.2 manifiestos dañados | El nuevo historial valida cada instantánea (`parse_snapshot`); una dañada no rompe nada y `rollback` hacia ella responde `io` sin cambios | `system/sumi-sddm-helper` |
| L1.3 timeouts | CLI: `run_helper` con `Popen` (si no se puede matar al helper root, no revienta) → `code: timeout`; `render_one`, `journalctl`, `fc-list`, AccountsService, `install` → `ConfigError(code="timeout")`. Helper: `journalctl` que no responde = sin líneas | `tools/sumi-sddm`, `tools/sumiconf/{greeterlog,state,avatar,install}.py`, helper |
| L1.4 sin usuario `sddm` | `HelperError(code="missing")` | helper `run_probe` |
| L1.5 `qt_tool` | `ConfigError(code="missing")` en vez de `sys.exit` | `tools/sumi-sddm` |
| L1 red final | CLI y helper: cualquier excepción imprevista → JSON `code: "internal"`, salida 1, traza completa en stderr (no se oculta) y, en el helper, `error:internal` en el registro (sin valores) | `main()` de ambos |
| L2 `system status` | Si la configuración del usuario no es válida, responde igual con el estado del sistema, `inSync: null` y `configError: {code, error, message}` | `tools/sumi-sddm` `cmd_system` |
| L3 pkexec | 126 → `denied`/`reason: cancelled`; 127 + «authentication agent» → `denied`/`noAgent`; 127 + «Not authorized» → `denied`/`notAuthorized`; otro 127 → `io`/`reason: exec`. `code` sigue siendo `denied` en los tres primeros (contrato api 1); `reason` lo precisa. El editor muestra `noAgent`/`notAuthorized` como error (no como «cancelado») | `tools/sumi-sddm` (`pkexec_reason`, `PKEXEC_REASONS`), `editor/sumi_sddm_editor/backend.py` |
| Mensajes del helper | La CLI da inglés específico para `incomplete`, `reverted` y `noHistory` | `tools/sumi-sddm` |
| I7 | La cabecera de `apply` exige `format` entero (`true` ya no vale) | helper `read_package` |
| Datos sensibles | Los mensajes nuevos llevan sólo tipos de excepción, `strerror`, rutas del sistema e ids; nunca contenido de archivos ni valores de configuración | — |

Códigos de salida: sin cambios (0 / 1 / 2). Contrato: sólo campos y códigos añadidos (`timeout`, `internal`,
`reason`, `configError`, `inSync: null`, campos de transacción), documentados en `docs/CLI-JSON.md`.

### Fase B — Integridad transaccional del helper

Nuevo almacenamiento en `/var/lib/sumi-sddm/` (0700, todo de root, sin seguir enlaces):

```
state.json            formato 2: seq (contador), cursor (instantánea actual), previousTheme, activatedConf,
                      activateBlob, originalSddmConf, lastChange, migrated
history/<id>.json     instantáneas inmutables; id = <seq 10 cifras>-<UTC>-<tipo>-<6 hex>
blobs/<sha256>        contenido (theme.conf.user, wallpapers, copias de sddm.conf), deduplicado
transaction.json      diario de la operación en curso (sólo existe mientras dura o si se interrumpió)
sddm.conf.original    /etc/sddm.conf de antes de la primera vez que el helper lo tocó (escrito una vez)
backups/              respaldos de ≤0.6.5: se importan, no se modifican
```

Secuencia de toda operación que cambia algo (`transaction()`):

1. **Precondiciones** (nada escrito todavía): tema y directorios con dueño/permisos correctos, `state.json` legible
   (o se detiene), entrada validada, prueba previa con el greeter, permiso de escritura (`os.access`) y espacio
   libre (`statvfs`, con 1 MiB de margen) en el tema, en `/etc` y en el estado.
2. **Preparación** (el greeter no ve nada de esto): bloques del antes y del después, instantánea nueva (creación
   con `link(2)`: nunca sobrescribe), `transaction.json` (antes/después por hash, estado antes/después, ids
   creados) y `state.json` = estado después. Un fallo aquí → `HelperError` «no se ha cambiado nada» y se borran el
   diario y la instantánea creada.
3. **Commit:** el tema (`install_user_files`, en orden imágenes → conf → sobrantes, todos los intermedios
   cargables) o `/etc/sddm.conf` (escritura atómica + comprobación del tema efectivo).
   - Falla → se repone el antes desde memoria, `state.json` = antes, se borra el diario → `ok:false`,
     `reverted: true`.
   - Falla también la reposición → `ok:false`, `incomplete: true`, `transaction: <id>`; el diario queda.
4. **Cierre:** se borra el diario. Si no se puede, `ok:true` con `warnings` (el cambio está hecho y registrado).
5. **Poda** (best-effort, tras el cierre): ≤32 instantáneas; primero ramas abandonadas y registros de
   `sddm.conf`, después los antepasados más antiguos; nunca el cursor. Lo podado va en `pruned` y en el registro.
   Los bloques sin referencia se borran sólo si no hay instantáneas ilegibles.

**Recuperación** (`recover_pending`, al empezar cualquier verbo root, bajo el bloqueo): con un diario presente se
mira lo que hay de verdad:

| Tema / `sddm.conf` ahora | Acción | Estado resultante |
|---|---|---|
| = «después» | `completed` | estado después; se conservan las instantáneas creadas |
| = «antes» | `reverted` | estado antes; se borran las instantáneas creadas |
| tema a medias | se repone el «antes» desde los bloques → `reverted` (o `kept` si faltan bloques) | estado antes; si `kept`, la siguiente instantánea guarda el tema tal cual |
| `sddm.conf` distinto de ambos | `kept` (sólo puede ser una edición posterior: se respeta) | estado antes |
| diario ilegible | se aparta como `transaction.json.damaged-*` (`quarantined`) | sin cambios; la siguiente instantánea recoge el tema |

La respuesta del verbo lleva `recovered: {action, verb, transaction}`.

**Estado dañado:** `apply`, `reset`, `rollback`, `activate` y `deactivate` sin tema se detienen antes de tocar nada
(`code: io`, `stateDamaged: true`, con la orden de recuperación en el mensaje). `deactivate TEMA` (la ruta de
recuperación por TTY) aparta el archivo como `state.json.damaged-*` y sigue con uno nuevo (`stateQuarantined`).

**Identificadores y orden (L4):** el orden lo da `seq`, que es `max(contador de state.json, mayor seq en
history/) + 1`: resiste a un estado apartado o restaurado. La hora UTC del nombre es informativa. Una colisión de
nombre (mismo seq, mismo sufijo) prueba con el siguiente seq; nunca se sobrescribe.

**`/etc/sddm.conf` original (L5):** `sddm.conf.original` se crea con `link(2)` la primera vez que `activate` o
`deactivate` lo tocan (o se importa del respaldo de activación más antiguo de 0.6.5) y nunca se sobrescribe ni se
poda. La copia de la activación vigente (`activateBlob`) está protegida de la poda, así que `deactivate` sigue
reponiendo byte a byte tras cualquier número de `apply`.

### Fase C — Rollback encadenado

- Historial (instantáneas con `parent`) separado de la posición (`state.cursor`).
- `rollback`: destino = `parent(cursor)`. Se decide **antes de escribir nada**; sin padre → `code: missing`,
  `noHistory: true`, sin ninguna escritura (ni siquiera la instantánea de referencia). El destino se revalida como
  una entrada de `apply` (bloques con su hash, `ini.validate` con el esquema actual, imágenes por contenido,
  `background` coherente) y pasa la prueba previa; dañado, inexistente o incompatible → error sin cambios.
- `rollback` sólo mueve el cursor: no crea instantáneas, así que la «copia de recuperación» no puede convertirse
  en el próximo destino. El estado del que se viene sigue en el historial (`backup` en la respuesta).
- Si el tema no coincide con el cursor (cambio a mano, migración), se guarda como instantánea `external` hija del
  cursor antes de volver (no se pierde) y el destino es el propio cursor.
- **`apply` después de retroceder:** la instantánea nueva cuelga del estado al que se volvió. Los estados
  posteriores siguen en el historial como rama abandonada (no se borran; son lo primero que poda el límite de 32) y
  `rollback` ya no pasa por ellos. No hay `redo` en esta fase.
- Respuesta: `restored` (id repuesto), `backup` (id del que se viene), `canRollback`.
- Concurrencia: todo bajo el `flock` del helper; dos operaciones simultáneas → una gana, la otra `busy`.

---

## 3. Archivos modificados

| Archivo | Qué |
|---|---|
| `system/sumi-sddm-helper` | Fases A, B y C (historial, bloques, transacciones, recuperación, migración, rollback encadenado, red final) |
| `tools/sumi-sddm` | `run_helper` con timeout seguro, `pkexec_reason`, `system status` tolerante, mensajes por campo, `qt_tool`, render con timeout, red final |
| `tools/sumiconf/schema.py` | Límite de cifras antes de `int()`; textos genéricos de `timeout` e `internal` |
| `tools/sumiconf/{avatar,greeterlog,install,state}.py` | `TimeoutExpired` → `ConfigError(code="timeout")` |
| `editor/sumi_sddm_editor/backend.py` | `denied` con `reason` `noAgent`/`notAuthorized` → error en vez de «cancelado» (3 líneas) |
| `tests/py/test_helper.py` | Adaptadas las 2 pruebas que fijaban el comportamiento antiguo; 33 nuevas (en proceso con fallos simulados, y por subproceso) |
| `tests/py/test_contract.py` | 2 nuevas: enteros enormes y `internal` |
| `tests/py/test_editor_backend.py`, `tests/py/fake_sumi_sddm.py` | 1 nueva: sin agente de polkit; modo `deny: "noagent"` en la CLI falsa |
| `docs/CLI-JSON.md` | Códigos `timeout`/`internal`, `reason`, `inSync: null` + `configError`, campos de transacción y de `rollback` |
| `docs/RECUPERACION.md` | Rollback en cadena, `sddm.conf.original`, sección «interrumpido o estado dañado» |
| `docs/FASE5-INSTALACION.md` | Nota fechada sobre la semántica real de `rollback` hasta 0.6.5 |

No se tocaron el greeter, el QML del editor, el empaquetado, el esquema de configuración ni la versión.

---

## 4. Decisiones arquitectónicas

1. **Diario + estado «después» escrito antes del commit**, en lugar de contabilidad después. Así, tras el commit
   sólo queda borrar el diario (un `unlink`, que no necesita espacio): el único fallo posible después de cambiar el
   tema no puede dejar el estado sin registrar. Alternativa descartada: escribir el estado después y compensar,
   que vuelve a abrir la ventana de M1 con el disco lleno.
2. **La verdad es el disco, no el diario.** La recuperación compara hashes reales del tema y de `sddm.conf` con el
   antes/después del diario; nunca «rehace» a ciegas. Por eso un diario dañado se puede apartar sin riesgo.
3. **Instantáneas inmutables + cursor**, en lugar de respaldos consumibles: es lo que hace posible la cadena sin
   alternar y conserva los estados posteriores. `link(2)` garantiza que ninguna instantánea ni el original se
   sobrescriban.
4. **Contenido por hash (`blobs/`)**: deduplica wallpapers repetidos entre instantáneas y permite validar cada
   restauración. El helper sigue sin abrir archivos del usuario.
5. **`code` estable, detalle en campos** (`reason`, `reverted`, `incomplete`, `noHistory`, `stateDamaged`,
   `nospace`): ningún cliente existente cambia de comportamiento; Sumi Shell y el editor siguen mostrando `message`.
6. **Pruebas en proceso**: el helper se carga como módulo (sin root, con la raíz falsa) para sustituir
   `write_atomic`, `statvfs`, `install_user_files` o la ruta del diario por versiones que fallan o «se cuelgan»
   (una `BaseException` que nada captura). No se añadió ningún gancho de fallos al código de producción.
7. **Sin dependencias nuevas**: sólo la biblioteca estándar (`secrets`, `copy`, `traceback`).

---

## 5. Compatibilidad y migraciones

- **Respaldos de 0.6.5 y anteriores:** en la primera operación root con un `state.json` sin `format` (o sin
  `state.json` pero con `backups/`), `migrate_legacy` importa cada `backups/<dir>/` válido en orden de su campo
  `time` (no del nombre, que lleva hora local): los de `apply/reset/rollback` forman la cadena inicial
  (`legacy-*`), los de `activate/deactivate` se guardan como registros de `sddm.conf`; el `activate` más antiguo
  da `sddm.conf.original` y el que citaba `activateBackup` pasa a `activateBlob` (la reposición exacta sigue
  funcionando). Cada archivo se verifica con su sha256; uno que no cuadra se omite y se lista en
  `state.migrated.skipped`. `backups/` no se modifica (prueba con un árbol byte a byte).
- Probado también con estado **escrito por el helper real de 0.6.5** (extraído de git en la prueba): dos `apply` y
  un `activate` con el viejo; con el nuevo, `rollback` ×2 recorre la cadena, el tercero informa del final y
  `deactivate` repone `/etc/sddm.conf` exacto.
- Limitación heredada: hasta 0.6.5 `rollback` borraba el respaldo que consumía, así que la cadena importada es lo
  que quedó en disco (cronológica), no necesariamente cada estado que existió.
- **Contrato CLI api 1:** sin cambios incompatibles. `inSync` puede ser `null` (Sumi Shell y el editor lo tratan
  como «no aplicado»: verificado por lectura en `~/Projects/Sumi-Shell`, sin modificarlo).
- Un estado o una instantánea de **formato más nuevo** se rechaza sin cambios («versión más nueva»).
- La instalación real migrará cuando el autor instale un paquete con este helper y ejecute la primera operación
  `system …`. No se ha tocado `/var/lib/sumi-sddm` del anfitrión.

---

## 6. Resultados de pruebas

| Suite | Antes (`83c2467`) | Después |
|---|---|---|
| Python (`unittest discover -s tests/py`, offscreen) | 193 OK (108,6 s) | **229 OK** (114,2 s) |
| — de ellas, `test_helper.py` | 21 | 54 |
| QML (`qmltestrunner`, software) | 57 pasadas | **57 pasadas** |
| `tools/sumi-sddm gen --check` | OK | OK |
| `qmllint` del tema | 0 avisos | 0 avisos |
| Imports sin usar / compilación con `-W error` (no hay linters instalados) | — | sin hallazgos nuevos (el `strict` sin usar del helper ya estaba en 0.6.5) |

Pruebas nuevas por requisito:

| Requisito | Pruebas |
|---|---|
| Enteros excesivamente grandes | `ErrorHandling.test_huge_integers_are_rejected_before_int`, `EnvelopeTest.test_huge_numbers_are_json_errors_not_tracebacks` |
| JSON inválido | `ErrorHandling.test_corrupt_journal_is_quarantined`, `EnvelopeTest.test_unexpected_errors_are_json_internal` (esquema ilegible), entradas inválidas existentes |
| Manifiestos corruptos | `ChainedRollback.test_damaged_previous_state_changes_nothing`, `test_newer_format_snapshot_changes_nothing`, migración con manifiesto `{corrupt` |
| Estado corrupto | `Transactions.test_corrupt_state_stops_every_verb_before_any_change`, `test_named_deactivate_recovers_with_corrupt_state` |
| Configuración activa inválida | `ChainedRollback.test_incompatible_previous_state_changes_nothing`, `test_manual_change_is_kept_before_going_back`, `CliErrors.test_status_reports_the_system_with_a_broken_user_config` |
| Fallos de escritura antes de modificar el tema | `test_state_write_failure_changes_nothing`, `test_journal_write_failure_changes_nothing` |
| Fallos de escritura después de modificar el tema | `test_disk_full_during_commit_is_reverted`, `test_failed_undo_is_incomplete_and_the_next_operation_recovers`, `test_journal_left_after_success_is_a_warning_not_an_error`, `test_failed_activation_check_is_reverted` |
| Disco lleno simulado | `test_no_space_is_detected_before_writing` (`statvfs`), `test_disk_full_during_commit_is_reverted` (`ENOSPC`) |
| Permisos insuficientes | `test_read_only_theme_is_detected_before_writing`, `test_journal_write_failure_changes_nothing` (`EACCES`) |
| Interrupción durante una transacción | `test_interrupted_commit_is_reverted_by_the_next_operation`, `test_interruption_after_the_commit_is_completed` |
| Recuperación de transacciones incompletas | las dos anteriores + `test_failed_undo_is_incomplete_and_the_next_operation_recovers` (recupera otro proceso) |
| Operaciones simultáneas | `test_concurrent_operations_one_wins` (dos procesos reales, greeter lento: `ok` + `busy`) |
| Colisiones de identificadores | `test_identifier_collisions_never_overwrite` |
| Cambios de hora del sistema | `test_clock_going_backwards_keeps_the_order` (2033 → 1998 → 2017) |
| Rollback consecutivo | `test_chain_and_end_of_history`, `Apply.test_reset_and_rollback_chain` (reescrita) |
| Rollback sin historial | `test_chain_and_end_of_history` (cuarto: nada escrito), `test_no_history_at_all_writes_nothing` |
| Apply después de rollback | `test_apply_after_rollback_starts_a_branch_and_keeps_later_states` |
| Migración de respaldos anteriores | `LegacyMigration.test_backups_from_065_become_the_initial_chain`, `test_state_written_by_the_065_helper` |
| Además | `test_original_is_kept_forever`, `test_history_is_pruned_visibly_and_keeps_the_chain`, `test_missing_blob_changes_nothing`, `test_missing_sddm_user_is_reported`, `test_unexpected_exception_is_json_internal`, `CliErrors.test_pkexec_outcomes_are_told_apart`, `test_helper_outcomes_get_specific_english`, `test_no_polkit_agent_is_an_error_not_a_cancel` (editor) |

---

## 7. Evidencia de resolución

Mismo procedimiento que en la auditoría (raíz falsa, greeter falso, subprocesos), ejecutado con el helper de
`83c2467` y con el nuevo:

| Caso | 0.6.5 (`83c2467`) | Bloque 1 |
|---|---|---|
| **M1** — `apply` válido, `state.json` = `{broken`, `apply` de otro valor | `code: io` y el tema **queda** con el valor nuevo | `code: io`, `stateDamaged: true`, el tema **sigue** con el anterior; nada escrito |
| **M2** — `apply` 10, 20, 30, 40 y `rollback` ×4 | 30 → 40 → 30 → 40 (alterna) | 30 → 20 → 10 → ∅ (el tema vacío anterior al primer `apply`); un quinto: `missing`, `noHistory` |
| M2 con A ya aplicado antes del helper (el ejemplo del encargo) | — | C → B → A → «no hay estados anteriores», sin escribir nada (`test_chain_and_end_of_history`) |
| Entero de 5000 cifras | traceback, sin JSON (auditoría §6.4) | `invalid`, «fuera de rango» |
| `{"format": true}` | aceptado | `invalid` |
| `rollback` con manifiestos dañados | traceback `JSONDecodeError`, sin JSON | `io` «el estado anterior está dañado», tema intacto |
| Fallo de commit (`ENOSPC` en `theme.conf.user`) | — (no había compensación) | `reverted: true`, tema, estado e historial idénticos a antes |

---

## 8. Riesgos residuales

1. **Sin prueba como root ni con pkexec real.** Todo se probó sin privilegios con la raíz falsa. Las diferencias
   como root (dueño 0, `os.access` siempre verdadero salvo en sistemas de solo lectura, `chown`) están cubiertas por
   el código existente, pero la primera ejecución real (y la migración del `/var/lib/sumi-sddm` del anfitrión)
   debe hacerla el autor tras instalar, comprobando con `sudo …-helper status` y `system status`.
2. **Espacio en `/var/lib`.** 32 instantáneas con wallpapers de hasta 40 MiB pueden ocupar ~1,3 GiB en el peor caso
   (0.6.5: 8 × 40 MiB). La deduplicación lo reduce mucho en la práctica, pero no hay límite por tamaño.
3. **`backups/` de 0.6.5 no se borra nunca** (por requisito). Ocupa lo mismo que antes; se puede borrar a mano tras
   comprobar la migración.
4. **Orden de la migración:** depende del `time` de cada manifiesto antiguo (reloj de entonces). No hay contador
   en los datos antiguos que lo mejore.
5. **Huérfanos inofensivos:** un corte entre escribir la instantánea nueva y el diario deja una instantánea sin
   referencia (no es el cursor ni el padre de nadie; la poda la quita primero); un fallo de preparación deja
   bloques sin referencia hasta la siguiente operación correcta. Con alguna instantánea ilegible, la limpieza de
   bloques se suspende (conservadora).
6. **La GUI no ve un `incomplete` pendiente** hasta la siguiente operación root: `system status` corre sin
   privilegios y el estado es 0700. Lo que sí ve siempre es el contenido real del tema (`applied`/`inSync`), que es
   la verdad.
7. **La recuperación al deshacer un tema a medias** repone el estado anterior sin repetir la prueba previa (era
   un estado ya aplicado y probado, o uno externo).
8. **M3 sigue abierto** (fase D): un avatar ilegible de otro usuario puede hacer fallar la prueba previa y, con
   ella, `apply`/`activate`/`rollback`.

---

## 9. Problemas pendientes

- Fases D–G del plan de la auditoría (M3, L6–L13, completions, matriz de autenticación en VM).
- `integration/sumi-shell/services/SddmTheme.qml` (copia de referencia) no conoce `reason`; Sumi Shell muestra
  `message`, que ya es específico. Se sincronizará con L13.
- El editor no expone `rollback` (sólo Restore = `deactivate`); fuera de alcance.
- `cmd_smoke`/`journal_for` (sólo desarrollo) siguen sin timeout.

---

## 10. Recomendaciones para el siguiente bloque

1. **Validación real antes de seguir:** paquete de prueba (sin subir versión hasta decidirlo), instalación por el
   autor y, en este orden: `sudo /usr/lib/sumi-sddm/sumi-sddm-helper status` (antes), `sumi-sddm system probe`
   (migra el estado real), `system status`, `system apply` sin cambios (`changed: false`) y, si se quiere,
   `rollback` + `apply` para volver. Revisar `state.migrated` con sudo.
2. **Fase D** con VM: M3 (avisos no esenciales en `probe.judge`), L7 y L8.
3. **Límite por tamaño del historial** (p. ej. 32 instantáneas o 512 MiB, lo que llegue antes), y una orden de
   sólo lectura para listar el historial si el autor la quiere.
4. **Fase E**: L6 (`sddmActive`), L11 (`pre_remove` con la lógica de `effective_theme`), L9/L10 y L13.
