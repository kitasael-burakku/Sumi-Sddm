# Sumi-SDDM — Block 1.3: correcciones transaccionales finales

| | |
|---|---|
| Fecha | 2026-11-29 |
| Base | `0.6.5` (`83c2467`) + bloques 1, 1.1 y 1.2, sin commit |
| Alcance | H1 (mensajes de polkit), H2 (documentación de la migración), H3 (diagnóstico del greeter), H4 (`/etc/sddm.conf` inexistente, vacío o con contenido), H5 (compatibilidad entre versiones) |
| Aplazado | H6 y L6 → fase E (con el caso real de plasmalogin); M3 y X11 → fase D; aviso `ResourceWarning` de la suite → investigación de estabilidad gráfica |
| Paquetes | `sumi-sddm 0.6.5-0.2` y `sumi-sddm-editor 0.6.5-0.2` (`TEST-BUILD`: diff `0c00020ff99c14df`) |
| Restricciones respetadas | Nada instalado en el anfitrión (sigue en 0.6.5-1, con su SDDM y su configuración sin cambios desde el 2026-11-28); Sumi Shell sin tocar; sin cambios visuales salvo el aviso de H1; `VERSION` sin cambios; sin dependencias nuevas; sin commits |

---

## 1. Resumen

Los cinco puntos aprobados están resueltos:

- **H4** se pudo hacer de forma focalizada, sin rediseñar el formato de estado ni el sistema transaccional.
- **H1, H3 y H4** se comprobaron en la VM con pkexec real, cortes de energía reales y el diálogo de KDE.
- **H2 y H5** son de documentación.

| | Antes del bloque | Después |
|---|---|---|
| Python | 246 | **261 OK** (`test_helper` 71 → 80, `test_greeterlog` 5 → 10, `test_editor_backend` +1) |
| QML | 57 | **57** |
| `gen --check` / `qmllint` (tema) | OK / 0 avisos | OK / 0 avisos |
| `check()` de `makepkg` | 71 + 14 + 39 | **80 + 14 + 40** |

**Recomendación:** dar por **cerrado el bloque transaccional** (fases A, B y C con las revisiones 1.1–1.3). Las
condiciones para la primera instalación en el anfitrión están en el §9.

---

## 2. Cambios

### H1 — polkit: cancelada o no concedida

| Archivo | Cambio |
|---|---|
| `tools/sumi-sddm` | `reason: notAuthorized` → «autenticación cancelada o no concedida; no se ha cambiado nada» / «Authentication was cancelled or not granted; nothing changed». Ya no dice «fallida», y tampoco afirma que se canceló. `cancelled` (126, cierto) y `noAgent` no cambian. `code: denied` y los valores de `reason` se mantienen (API 1) |
| `editor/sumi_sddm_editor/backend.py` | `notAuthorized` → **aviso** con el `message` de la CLI; `cancelled` → aviso como antes; `noAgent` → error |
| `docs/CLI-JSON.md` | Fila `denied`: qué significa cada `reason`, que con el agente de KDE Cancelar llega como `notAuthorized`, y cómo mostrarlos |
| Pruebas | `CliErrors.test_pkexec_outcomes_are_told_apart` comprueba el texto neutro; `test_editor_backend.test_not_authorized_is_a_neutral_notice` (nueva); la CLI falsa admite `deny: "notauth"` |

### H2 — Migración (documentación)

- `docs/RECUPERACION.md`, nueva sección «Cuándo se migra el historial de 0.6.5»: la migración ocurre en la primera
  operación que llama a `prepare_state` (`apply`, incluso con `changed: false`, `reset`, `rollback`, `activate` y
  `deactivate`). `probe` recupera transacciones pendientes pero **no** migra. El comportamiento de `probe` no cambia.
- Errata en `docs/audits/STABILITY-SECURITY-BLOCK1.1-2026-11-29.md` (§10, paso 4).

### H3 — `system log` sin falsos positivos

| Archivo | Cambio |
|---|---|
| `tools/sumiconf/greeterlog.py` | `config_time(theme_dir)`: el mtime más reciente del directorio del tema, de `backgrounds/` y de `theme.conf.user`. El helper escribe con `rename`, así que aplicar o quitar mueve el del directorio; se calcula sin privilegios. `summarize(…, config_time=…)` solo compara `custom` con greeters que arrancaron **después** de aplicar (`config: same`). Con uno anterior → `changedAfter`; sin hora fiable → `unknown`. En esos dos casos no se compara, se informa (`customChecked: false`) y no se da por bueno ni por malo |
| `tools/sumi-sddm` | Pasa `config_time`; en texto añade «(la configuración se aplicó después de este arranque: no se compara)» o «(no se sabe cuándo se aplicó…)» |
| `docs/CLI-JSON.md` | `configTime`, `config`, `customChecked` |
| Pruebas (`test_greeterlog.py`) | Configuración anterior (se compara y detecta el desajuste), posterior (no es un problema), horas desconocidas (sin hora de configuración o sin hora del greeter) y errores reales tras un cambio posterior (`TypeError`, `Cannot open` y falta de `ready` siguen siendo problemas); `config_time` lee el directorio |

Los avisos QML, los fallos de carga, la falta de `ready` y los recuentos de autenticación no cambian.

### H4 — `/etc/sddm.conf`: inexistente, vacío o con contenido

Diseño focalizado, compatible con el formato 2: no hay campos obligatorios nuevos ni cambia la versión de ningún
formato.

| Pieza | Cambio |
|---|---|
| Diario | `sddmConf.before/after` admite el valor `"absent"` además de un sha256 (`ABSENT`, `conf_hash`, `valid_txn`) |
| Commit y compensación | `put_conf(None)` = `remove_conf()`: borra solo un archivo regular de root (nunca un enlace) y hace `fsync` de `/etc`; `put_conf(datos)` = `write_atomic` como antes |
| Recuperación | `conf_now()` devuelve `"absent"` si no existe; se compara igual que un hash (`completed`, `reverted` o `kept`) |
| Estado | Campo opcional `activateExisted` (`true`/`false`) en cada `activate` nuevo; `originalSddmConf.existed` cuando se sabe; `sddmConfExisted` en las instantáneas `activate`/`deactivate` |
| `deactivate` | `activateExisted: false` y archivo sin tocar desde la activación → se **borra** (se repone la ausencia). Con contenido o vacío → byte a byte, como antes. **Sin** el campo (estados anteriores o migrados de 0.6.5) → comportamiento compatible: se repone la copia guardada, vacía si lo era, sin deducir que no existía |
| Documentación | `RECUPERACION.md`: los tres casos, `existed`, y qué hacer a mano |

Pruebas nuevas (`OriginalAbsence`, 9):
- los tres estados;
- estado ambiguo → archivo vacío;
- activación fallida desde la ausencia → se borra lo creado;
- corte antes del `unlink` → `reverted`;
- corte después del `unlink` → `completed`;
- corte tras crear desde la ausencia → `completed`;
- un enlace simbólico en `/etc/sddm.conf` no se borra nunca.

### H5 — Compatibilidad entre versiones (documentación)

`docs/RECUPERACION.md`, nueva §5 «Volver a 0.6.5-1 (o alternar versiones)»:
- reinstalar 0.6.5-1 **no** restaura el estado anterior;
- 0.6.5 ignora `history/` y `blobs/`;
- su `deactivate` ya no es byte a byte;
- **poda `backups/` a 8**;
- su `rollback` alterna;
- lo aplicado con 0.6.5 tras migrar **no** se incorpora al historial nuevo;
- **no se recomienda alternar**;
- procedimiento de vuelta atrás completa con una copia tomada antes de actualizar.

No se implementó reimportación automática.

---

## 3. Paquetes

| Paquete | sha256 |
|---|---|
| `sumi-sddm-0.6.5-0.2-any.pkg.tar.zst` | `4e464e455edb4b55d9dbc44084fda366dce71f5e68ace6cf725327f28ce61707` |
| `sumi-sddm-editor-0.6.5-0.2-any.pkg.tar.zst` | `17c3d5ec128b9a48040a65730cd01cecc8576e7aef80c1634fb6fc54a0a7dc1a` |

- Construidos en `build/test-block1.3/` (ignorado por git) con un PKGBUILD derivado: `pkgrel=0.2` y descripción
  `[TEST BUILD stability-block1.3, not for production]`. El oficial no cambia.
- Orden de versiones: `0.6.5-0.1` < `0.6.5-0.2` < `0.6.5-1` (`vercmp`).
- El helper del paquete es idéntico (`cmp`) al del árbol; `TEST-BUILD` lleva base y diff.
- `namcap`: los mismos avisos que el estable.
- En la VM, `sha256sum -c` correcto y actualización desde 0.6.5-0.1 sin incidencias.

---

## 4. Validación en la VM (`archlinux`, CachyOS)

| # | Prueba | Resultado |
|---|---|---|
| 1 | Cancelar el diálogo real de KDE desde la CLI | **Pasa** (autor): `autenticación cancelada o no concedida; no se ha cambiado nada`. Journal: `FAILED to authenticate` → `Not authorized`; el helper no se ejecutó |
| 1 | Cancelar desde Sumi Settings | **Pasa** (autor): **aviso** «Authentication was cancelled or not granted; nothing changed», sin el banner rojo |
| 2 | Autenticación correcta (CLI y editor) | **Pasa**: «configuración aplicada al tema instalado» / «Applied to the login screen»; journal `Executing command … helper apply` |
| — | Editor durante la operación privilegiada | **Pasa** (autor): con el diálogo abierto, la ventana respondió (navegación y controles) y no se congeló en ningún momento |
| 3 | Sin agente (regla `AUTH_ADMIN`, SSH sin tty) | **Pasa**: `denied` + `noAgent`, error con la explicación |
| 4 | Autorización denegada (sin regla, `allow_any=no`) | **Pasa**: `denied` + `notAuthorized`, texto neutro |
| 5 | `system log` con la configuración aplicada antes del arranque | **Pasa**: `config: same`, se compara `custom=8`, OK |
| 5 | Después de aplicar otra configuración | **Pasa**: el mismo greeter, OK, con «se aplicó después de este arranque: no se compara»; `customChecked: false`, sin problemas. Tras iniciar sesión: «1 correctos, 0 fallidos» |
| 6 | Estado legado ambiguo (escrito por 0.1, sin `activateExisted`) | **Pasa**: se repone un archivo vacío (compatible) |
| 6 | Original inexistente | **Pasa**: `activate` lo crea (`activateExisted: false`) y `deactivate` lo **borra**; el tema efectivo vuelve a breeze |
| 6 | Original vacío | **Pasa**: vuelve un archivo de 0 bytes, byte a byte |
| 6 | Original con contenido | **Pasa**: byte a byte (47 B, `e5edebbe03…`) |
| 7 | Corte al desaparecer el archivo (`deactivate` reponiendo la ausencia) | **Pasa**: el `unlink` aún no era durable; tras arrancar, el archivo seguía y el diario decía `after: "absent"` → `reverted`; Sumi seguía activo |
| 7 | Corte 3 ms después del diario | **Pasa**: `reverted` |
| 7 | Corte al aparecer el archivo (`activate` desde la ausencia) | **Pasa**: diario `before: "absent"`, archivo no durable → `reverted`; sigue sin existir |
| 7 | Corte 0,8 ms después de desaparecer | **Pasa**: ausencia **durable** con el diario pendiente → `completed`; estado «después» (sin `activateExisted`), breeze efectivo |
| 8 | Smoke: `activate`, `apply`, `rollback`, `apply`, `status` | **Pasa**: `inSync: true`; la poda real aparece en el registro (`prune 1`) al superar las 32 instantáneas |

Durante las pruebas automáticas se usó la regla de polkit de pruebas, limitada a `sddmeditor` y a la acción de Sumi,
y se retiró para las pruebas gráficas. El acceso de pruebas sigue limitado a la red NAT y no se amplió ningún permiso.

---

## 5. Riesgos pendientes

| Riesgo | Estado |
|---|---|
| Timeout gráfico: dejar el diálogo de KDE abierto más de 10 minutos | **Pendiente (opcional).** La premisa (`notStarted` si pkexec aún espera la contraseña) está probada con el pkexec setuid real (bloque 1.2, paso 10) y por unidad; falta la prueba de 10 minutos con el diálogo gráfico |
| `notAuthorized` agrupa la cancelación y la denegación | Aceptado: es lo que da pkexec; el texto no afirma ninguna de las dos |
| H3 usa los mtime del tema | Una actualización del paquete también los mueve: el greeter anterior a la actualización se informa como `changedAfter` (conservador: no se compara, no es un falso positivo) |
| H4 en estados anteriores | Un estado previo a 1.3 con `/etc/sddm.conf` originalmente inexistente sigue reponiendo un archivo vacío hasta la siguiente activación (compatible y equivalente para SDDM) |
| Aviso `gc: 35 uncollectable objects` al cerrar la suite completa | Aplazado; no afecta a ninguna prueba |
| Fases D y E | M3, X11, H6 y L6 siguen abiertos según el plan |

---

## 6. Estado de la VM

- `sumi-sddm 0.6.5-0.2` (+ editor) instalado, Sumi activo, configuración aplicada (`inSync: true`).
- Regla de polkit de pruebas retirada (en `/root/49-sumi-block12-test.rules.off`).
- SSH por clave, `ufw` limitado a 192.168.122.0/24 y sudo de pruebas, como en el bloque 1.2.
- Instantáneas: `delivered` → `clean` → `pre-block1.2` → `post-block1.2` → **`post-block1.3`**. Se conserva para
  las fases siguientes.

---

## 7. Archivos modificados en este bloque

`tools/sumi-sddm`, `tools/sumiconf/greeterlog.py`, `system/sumi-sddm-helper` (H4),
`editor/sumi_sddm_editor/backend.py` (H1), `tests/py/test_helper.py`, `tests/py/test_greeterlog.py`,
`tests/py/test_editor_backend.py`, `tests/py/fake_sumi_sddm.py`, `docs/CLI-JSON.md`, `docs/RECUPERACION.md`,
`docs/audits/STABILITY-SECURITY-BLOCK1.1-2026-11-29.md` (errata). En total, el árbol de trabajo respecto a
`83c2467`: 16 archivos, +2397 / −185, más `docs/audits/`.

---

## 8. Recomendación sobre el cierre

El endurecimiento transaccional cumple lo pedido en los bloques 1–1.3:

- errores siempre en JSON;
- ninguna respuesta ambigua tras cambiar algo;
- recuperación idempotente, probada con cortes reales en todas las etapas;
- historial en cadena con límites;
- migración real de 0.6.5;
- `/etc/sddm.conf` repuesto en sus tres estados;
- mensajes de polkit honestos.

No quedan hallazgos abiertos de severidad Medium o superior en este ámbito. **Se recomienda cerrar el bloque
transaccional.**

## 9. Siguientes pasos propuestos (requieren aprobación)

1. Commit de los bloques 1–1.3 (cuando lo autorices) y decidir la versión pública (p. ej. 0.7.0, por el cambio de
   formato del estado), con el PKGBUILD oficial.
2. Primera instalación en el anfitrión, con copia previa (`sudo tar -C / -cpf /root/sumi-antes.tar var/lib/sumi-sddm
   etc/sddm.conf usr/share/sddm/themes/sumi/theme.conf.user usr/share/sddm/themes/sumi/backgrounds`) y la secuencia
   del §10 del bloque 1.1 (con la errata del paso 4).
3. Fase D (M3, X11, L7, L8) usando la VM desde `post-block1.3`.
