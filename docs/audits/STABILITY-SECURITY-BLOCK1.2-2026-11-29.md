# Sumi-SDDM — Block 1.2: validación del paquete de prueba en una VM

| | |
|---|---|
| Fecha | 2026-11-29 |
| Paquete probado | `sumi-sddm 0.6.5-0.1` + `sumi-sddm-editor 0.6.5-0.1` (bloques 1 y 1.1; `TEST-BUILD` con diff `cc8834b9783e9315`) |
| Referencia | `sumi-sddm 0.6.5-1` (estable; su helper es idéntico al instalado en el anfitrión) |
| Plan ejecutado | `docs/audits/STABILITY-SECURITY-BLOCK1.1-2026-11-29.md` §10 (14 pasos), más cortes de energía deterministas |
| Anfitrión | Sin cambios: paquete 0.6.5-1, `~/.config/sumi-sddm` sin modificar desde el 2026-11-28, SDDM activo; sin instalar nada; sin commits |

Leyenda: **Pasa** · **Hallazgo** (comportamiento a corregir o documentar) · **Pendiente** (no se pudo probar aquí).

---

## 1. Resumen

El paquete de prueba **pasa** la validación en un sistema real: CachyOS, SDDM 0.21 con greeter Wayland, pkexec
setuid, el helper como root y la prueba previa como `sddm`:

- **Migración real** de un historial creado por 0.6.5-1: 6 respaldos importados, 0 omitidos, `backups/` intacto byte a
  byte y deduplicación (131 KB de bloques frente a 264 KB de respaldos).
- **Rollback en cadena** real: 7 pasos hasta `noHistory`, el último sin escribir nada.
- **`/etc/sddm.conf`** se repone byte a byte con `sddm.conf.original`, y la reactivación es idéntica a la de 0.6.5.
- **7 cortes de energía reales** (`sysrq-b` dentro de la VM, sin `sync`, y `virsh destroy`), en todas las etapas,
  incluido un **tema a medias durable**. Siempre se arrancó con SDDM y Sumi, y la siguiente operación dejó el
  estado coherente (`completed`, `reverted`, o nada que hacer).
- **pkexec real**: `noAgent` y `notAuthorized` se distinguen, y en ninguno de los dos casos se ejecuta el helper.
  La premisa del timeout queda confirmada: uid `1000 0 0 0` y `kill()` posible mientras pide la contraseña;
  uid `0 0 0 0` y EPERM con el helper en marcha; `run_helper` espera y devuelve la respuesta cierta.
- **Interfaz real** (pruebas hechas por el autor): contraseña incorrecta, Bloq Mayús, Esc, selector de sesión e
  inicio de sesión en Plasma Wayland; aplicar con el diálogo de KDE desde la CLI y desde Sumi Settings.
- **Ida y vuelta** estable ↔ prueba sin errores.

**Hallazgo principal (H1, Medium, regresión del bloque 1):** con el agente de polkit de KDE, **Cancelar** no produce
el código 126 de pkexec, sino 127 «Not authorized», igual que una autenticación fallida. La distinción añadida en
el bloque 1 lo muestra como «fallida o no autorizada», y en el editor como un **error rojo**; en 0.6.5 era un aviso
neutro. Hay propuesta de corrección (§6); **no se ha aplicado**.

---

## 2. Entorno y preparación

| Elemento | Detalle |
|---|---|
| VM | Dominio libvirt `archlinux` (`qemu:///system`), la única definida; dentro, CachyOS con hostname `cachyos` (confirmado con el agente invitado) |
| Hardware virtual | q35, UEFI con Secure Boot (OVMF, NVRAM raw), 6 vCPU, 8 GiB, virtio qcow2 (caché por defecto), red NAT `default` (192.168.122.175) |
| Sistema | Kernel 7.3.6-3-cachyos, ext4, SDDM 0.21.0-8 (`DisplayServer=wayland`, compositor `kwin_wayland`), polkit 128, polkit-kde-agent 6.8.3, Qt 6.12.1, Python 3.14.10; solo hay sesión Plasma Wayland |
| Usuarios | `sddmeditor` (pruebas; en el grupo `nopasswdlogin`, que el PAM de SDDM de esta VM **no** usa) y `prueba` |

Cambios hechos en la VM (autorizados; todos reversibles con las instantáneas):

| Cambio | Por qué |
|---|---|
| **El gestor activo era `plasmalogin.service`, no SDDM** → `systemctl disable plasmalogin; enable sddm` | El plan exige SDDM activo (hallazgo del entorno, no del producto) |
| `sshd` activado; clave ed25519 dedicada (solo en el scratchpad de la sesión del anfitrión) en `~sddmeditor/.ssh/authorized_keys`; `ufw allow from 192.168.122.0/24 to port 22` | Comunicación y transferencia sin contraseñas |
| `/etc/sudoers.d/90-sumi-block12`: `sddmeditor` con sudo sin contraseña | Automatizar sin escribir la contraseña en ningún sitio |
| Regla de polkit **solo de pruebas** `49-sumi-block12-test.rules` (`YES`/`AUTH_ADMIN` para `org.sumi.sddm.helper` y `sddmeditor`) | pkexec real por SSH; se retiró para las pruebas del diálogo y al final (queda en `/root/49-sumi-block12-test.rules.off`) |

La contraseña de pruebas no aparece en ningún script, archivo ni informe.

**Instantáneas.** libvirt rechaza las instantáneas internas con UEFI pflash y NVRAM raw («internal snapshots of a VM
with pflash based firmware require QCOW2 nvram format»). Por decisión del autor se usaron instantáneas **externas
de disco**, con el sistema de archivos congelado por el agente invitado (`--disk-only --atomic --quiesce`). La NVRAM
no se incluye.

```
delivered       estado entregado (plasmalogin activo, sin sshd)
└─ clean        SDDM activo (breeze), sshd, sudo de pruebas; sin Sumi
   └─ pre-block1.2   estable 0.6.5-1 con historial real, Sumi activo
      └─ post-block1.2   tras la validación: 0.6.5-0.1 instalado, regla de polkit retirada
```

**Paquetes transferidos** (`sha256sum -c` correcto en la VM):

| Paquete | sha256 |
|---|---|
| `sumi-sddm-0.6.5-1-any.pkg.tar.zst` | `162ccbf2bb53791cd0a6725696305913aeb88a124e40b4218a48540e8c063396` |
| `sumi-sddm-editor-0.6.5-1-any.pkg.tar.zst` | `c7de4079854b320d9eff1c7c03465f40a47a2b9f53ab47660813eedf5f389ff7` |
| `sumi-sddm-0.6.5-0.1-any.pkg.tar.zst` | `ffe8eee1f7e323e3eaf915e1193e0b243ddaa6efa3fafd4f5515784b0568e76c` |
| `sumi-sddm-editor-0.6.5-0.1-any.pkg.tar.zst` | `4656e60db9264ca1796150eff66d2394caa0701ff24d0c9749bbadd12b7f321b` |

**Historial real con 0.6.5-1** (antes de `pre-block1.2`):
1. `config set` + `wallpaper set` (PNG 1920×1080) + `apply`.
2. `notchRadius=30` + `apply`.
3. Segundo wallpaper + `apply`.
4. `activate`.
5. `clockSeconds` + `apply`.
6. `rollback` (semántica antigua).
7. `notchRadius=24` + `apply`.

Quedaron 6 respaldos en `backups/` (el `rollback` antiguo consumió uno). Antes no existía `/etc/sddm.conf`, así que
la activación lo creó, y el «original» es un archivo **vacío**. La prueba previa real corrió como `sddm`
(`ready users=2 sessions=1`).

---

## 3. Resultados del plan

| # | Paso | Resultado |
|---|---|---|
| 1 | Copia del estado antiguo (`/root/sumi-state-065.tar`) y huellas de `backups/` (15 archivos) | Pasa |
| 2 | `pacman -U` del 0.6.5-0.1 | Pasa: aviso de bajada de versión; descripción `[TEST BUILD stability-block1.1…]`; `/usr/share/doc/sumi-sddm/TEST-BUILD` con base y diff |
| 3 | `system status` sin root | Pasa: `installed`, `sumi` activo, `inSync: true` |
| 4 | `system probe` | Pasa la prueba previa, pero **no migra** (H2: `probe` no llama a `prepare_state`; el plan del bloque 1.1 lo daba por hecho) |
| 5 | `system apply` sin cambios | Pasa: `changed: false`; **aquí** se migró: `migrate imported:6 skipped:0`, `format: 2`, cadena en el orden de `time`, `activateBlob` y `sddm.conf.original` (0 bytes, fuente `legacy:…-activate-…`), `backups/` idéntico byte a byte |
| 6 | Cambio + `apply`, después `rollback` ×7 | Pasa: apply → `external` (estado actual, hijo del cursor) → 4 legados → … → tema vacío; el 7.º: `missing`, `noHistory`, «There is no earlier applied state to go back to», sin escribir nada (< 1 s) |
| 7 | `deactivate` / `activate` | Pasa: `/etc/sddm.conf` == `sddm.conf.original` byte a byte; reactivar da el mismo archivo que 0.6.5 (`2022271a…`); repetir `activate`: `changed: false`; el original no cambia de fecha |
| 8 | Cancelar el diálogo de KDE (CLI y Sumi Settings) | Nada cambia (el registro del helper no tiene entrada), pero se informa como `notAuthorized` → **H1** |
| 9 | Sin agente (`AUTH_ADMIN` desde SSH sin tty) / sin regla (SSH, `allow_any=no`) | Pasa: `denied` + `noAgent` / `denied` + `notAuthorized`; el helper no se ejecuta |
| 10 | Timeout con pkexec setuid real | Pasa: esperando la contraseña (agente de texto en tty), uid `1000 0 0 0` y `kill()` OK, `rc -9`, sin ejecutar el helper; con el helper en marcha, uid `0 0 0 0` y `kill()` → EPERM, respuesta real `ok`; `run_helper(timeout=1)` esperó y devolvió `ok` en 8,1 s |
| 11 | Cortes de energía | Pasa (§4) |
| 12 | Reinicio y entrada real en Sumi | Pasa (autor): Sumi visible; contraseña incorrecta → mensaje y campo vacío; Bloq Mayús; Esc; selector de sesión; entrada correcta en Plasma Wayland. Journal: `Authentication … failed` (1) y `successful` (1), sesión `plasma.desktop` |
| 13 | `sumi-sddm system log` | Funciona; tras el corte 6 marcó el greeter **OK**; tras aplicar cambios desde la sesión, un falso «PROBLEMAS» (**H3**, anterior a este bloque) |
| 14 | Volver al estable y regresar | Pasa con efectos esperados (§5) |

Aplicaciones con el diálogo real de KDE y la contraseña correcta: CLI (`notchRadius=26`) → «configuración aplicada
al tema instalado»; Sumi Settings → «Applied to the login screen». El journal muestra `pkexec … Executing command …
sumi-sddm-helper apply`.

---

## 4. Cortes de energía

Método: un vigilante como root dispara `echo b > /proc/sysrq-trigger` (reinicio inmediato **sin sync**: se pierde
la caché de páginas del invitado, como en un corte real) cuando aparece `transaction.json` (más un retardo) o
cuando aparece el temporal de la configuración nueva. Se usó una imagen de ruido de 33 MB para ensanchar la ventana
del commit. Tras cada arranque se inspecciona **sin ejecutar ningún verbo**; después, `system probe` (recupera) y se
vuelve a inspeccionar. La propia simulación borró dos scripts de prueba escritos sin `fsync` segundos antes del
primer corte: prueba de que el corte es realista.

| Corte | Disparo | Disco tras el arranque (sin tocar) | Siguiente operación | Final |
|---|---|---|---|---|
| c1 | diario renombrado, antes del `fsync` de `STATE` | sin diario; tema y estado «antes»; 1 temporal | nada que recuperar; `sweep 1` | coherente |
| c2 | +50 ms | diario; tema y estado «después» | `recover apply:completed` | coherente, `notchRadius` nuevo |
| c3 | +10 ms | diario; estado «después», tema «antes» | `reverted` | coherente |
| c4 | +3 ms | diario; estado y tema «antes» | `reverted` | coherente |
| ×4 | +6/12/20/30 ms (wall-a → imagen grande) | estado «después», tema «antes» (a 30 ms, el temporal de la imagen a medio escribir) | `reverted` (+ barrido del temporal) | coherente |
| c5 | en cuanto cambia el inodo de `user.png` | el `rename` aún no era durable: tema «antes» + temporal | `reverted`, `sweep 1` | coherente |
| **c6** | al aparecer el temporal de la conf (tras el `fsync` de `backgrounds/`) | **tema a medias durable**: wallpaper nuevo + conf vieja; estado «después» | `reverted` desde los bloques | coherente; el greeter de ese arranque cargó el tema intermedio: `system log` → **Sumi OK** |
| c7 | `virsh destroy` a los 6,2 s de un `apply` | sin diario (cayó en la prueba previa) | nada | coherente |

En todos los casos SDDM arrancó con Sumi, `themeMatchesCursor` acabó siendo verdadero, no quedaron diario ni
temporales y la prueba previa posterior fue correcta. La parte del usuario (`config set` y `wallpaper set` justo
antes del corte) también sobrevivió.

---

## 5. Compatibilidad estable ↔ prueba

- **Prueba → estable** (`pacman -U` del 0.6.5-1: actualización limpia, `TEST-BUILD` retirado). El helper estable
  funciona con el `state.json` de formato 2: lee `previousTheme` e ignora `history/`, `blobs/` y los campos nuevos.
  Efectos esperados, que ya anotaba el plan:
  - su `deactivate` ya no puede reponer byte a byte (no conoce `activateBlob`) y quita la línea `Current`: deja
    `[Theme]` vacío y el tema efectivo vuelve a ser breeze;
  - vuelve a escribir en `backups/` y lo poda a 8 (**borró los 2 respaldos legados más antiguos**);
  - su `rollback` alterna.
- **Estable → prueba** (bajada de versión con aviso): todo correcto. El cursor seguía describiendo el tema (el
  `rollback` del estable había vuelto justo a ese estado), así que `apply` colgó lo nuevo de él; `rollback`,
  `deactivate` y `activate`, correctos.
- **Limitación:** lo que se aplica mientras está instalado el estable no entra en el historial nuevo: queda en
  `backups/`, y no se reimporta porque el estado ya es de formato 2 (**H5**).

---

## 6. Hallazgos

### H1 — Cancelar el diálogo de KDE se informa como «autenticación fallida» (Medium, regresión del bloque 1)

- **Evidencia.** Journal de la VM: `polkit-kde-authentication-agent-1: Dialog cancelled … Completed: false`, luego
  `polkitd: Operator of unix-session:5 FAILED to authenticate to gain authorization for action
  org.sumi.sddm.helper`, y `pkexec: … Error executing command as another user: Not authorized` (salida 127).
  Pasa igual desde la CLI (`autenticación fallida o no autorizada; no se ha cambiado nada`) y desde Sumi Settings
  (error rojo «Authentication failed or this user is not allowed to do it; nothing changed»). Con una contraseña
  incorrecta, el agente de KDE vuelve a pedirla («Trying again»), así que en la práctica «Not authorized» solo
  llega al **cancelar**.
- **Causa.** pkexec devuelve 126 solo si el agente responde «dismissed»; el de KDE completa la sesión sin
  autorización. Para pkexec, cancelar y fallar son lo mismo, y el bloque 1 eligió el texto de «fallida».
- **Impacto.** Solo cambia el mensaje (no cambia nada en el sistema), pero empeora frente a 0.6.5: un gesto normal
  (cancelar) aparece como un error.
- **Corrección propuesta (no aplicada).** Mantener `code: denied` y `reason` tal como lo dice pkexec, pero:
  - para `notAuthorized`, un texto neutro: «Authentication was cancelled or not granted; nothing changed»;
  - en el editor, mostrar `notAuthorized` como **aviso** (como `cancelled`) y dejar como error solo `noAgent`;
  - documentar en `CLI-JSON.md` que, con agentes gráficos, `notAuthorized` suele ser una cancelación.
  - Pruebas: ajustar `CliErrors.test_pkexec_outcomes_are_told_apart` y la del editor.

### H2 — `system probe` no migra el estado (Low, documentación)

`v_probe` no llama a `prepare_state`; solo migran `apply`, `reset`, `rollback`, `activate` y `deactivate`. El
paso 4 del plan del bloque 1.1 lo daba por hecho. La recuperación de transacciones sí corre con `probe` (está en
`main`), y así lo dice `RECUPERACION.md`. **Propuesta:** corregir el plan y documentar que la migración ocurre en la
primera operación que cambia algo (o, si se prefiere, que `probe` también migre).

### H3 — `system log` juzga greeters pasados con la configuración actual (Low, anterior a este bloque)

`cmd_system_log` calcula `custom` esperado a partir del `theme.conf.user` aplicado **ahora**. Tras aplicar cambios en
la misma sesión, el greeter de ese arranque aparece como «PROBLEMAS · se esperaba custom=8 … custom=6». Es un falso
positivo. **Propuesta:** comparar solo si `lastChange.time` es anterior al arranque del greeter, o informar
«configuración cambiada después» sin marcarlo como problema.

### H4 — La reposición «exacta» crea un `/etc/sddm.conf` vacío si antes no existía (Informational, anterior a este bloque)

Si no había `/etc/sddm.conf`, la copia de la activación es vacía y `deactivate` deja un archivo de 0 bytes en vez de
ninguno. En la práctica es equivalente (SDDM lo ignora). Se puede registrar «no existía» y borrarlo al desactivar.

### H5 — Lo aplicado con el estable tras migrar no entra en el historial (Low, compatibilidad)

Después de volver al estable y regresar, los respaldos nuevos de `backups/` no se importan, y la poda del estable a
8 borra respaldos legados. Son datos del estable, no se pierde el estado activo. **Propuesta:** documentarlo en la
nota de actualización (no mezclar versiones) o importar los `backups/` posteriores a `migrated.time`.

### H6 — La copia del wallpaper del usuario no sincroniza el directorio (Informational, CLI sin privilegios)

`image.copy_validated` sincroniza el archivo, pero no el directorio, tras el `rename`. En los cortes sobrevivió (ext4
con journal); encaja con L9 de la auditoría (fase E).

### Entorno (no del producto)

- La VM tenía **plasmalogin** como gestor de inicio; se cambió a SDDM para la validación. Con SDDM inactivo, `system
  activate` habría respondido «Sumi será la pantalla de inicio la próxima vez» sin serlo: es exactamente L6 de la
  auditoría (fase E), y ahora está reproducido.

---

## 7. Pendiente

- **X11:** no hay sesiones X11 en la VM (solo Plasma Wayland) y el greeter corre en Wayland. Probarlo exige
  instalar `plasma-x11-session` y `DisplayServer=x11`.
- **M3** (avatar ilegible de otro usuario): el segundo usuario existe; queda para la fase D.
- **Timeout `notStarted` con el diálogo de KDE abierto más de 10 min:** opcional; la premisa ya está probada con el
  pkexec real (paso 10).
- **Corte de energía del anfitrión** (no solo del invitado): fuera del alcance de una VM. Con la caché por defecto,
  los `fsync` del invitado llegan al disco del anfitrión como `flush`.
- **NVRAM**: no está en las instantáneas (limitación elegida).

---

## 8. Estado en que queda la VM

- Instalado `sumi-sddm 0.6.5-0.1` (+ editor), Sumi activo, configuración de pruebas aplicada.
- SDDM activo y plasmalogin desactivado.
- Regla de polkit de pruebas retirada (en `/root/49-sumi-block12-test.rules.off`).
- Siguen el acceso SSH por clave, la regla de `ufw` y el sudo sin contraseña de pruebas. Para retirarlos:
  `sudo rm /etc/sudoers.d/90-sumi-block12`, `sudo systemctl disable --now sshd`, `sudo ufw delete allow from
  192.168.122.0/24 to any port 22 proto tcp` y borrar la clave de `~/.ssh/authorized_keys`.
- Instantáneas `delivered`, `clean`, `pre-block1.2` y `post-block1.2`. Para volver a una: con la VM apagada,
  `virsh -c qemu:///system snapshot-revert archlinux <nombre>`.

---

## 9. Recomendaciones

1. **Antes del anfitrión, corregir H1** (texto neutro y aviso en el editor) con sus pruebas; es pequeño y
   focalizado. Opcionalmente, H2 (documentación o migración en `probe`) y H3.
2. Reconstruir el paquete de prueba (`0.6.5-0.2`), repetir en la VM solo los pasos afectados (8, 13) desde
   `post-block1.2`, y entonces decidir la instalación en el anfitrión, con copia previa de `/var/lib/sumi-sddm` y
   `/etc/sddm.conf`.
3. Dejar escrito en la nota de la versión que no conviene alternar entre el estable y la nueva (H5).
4. Fase E: L6 tiene ya un caso real (plasmalogin activo con SDDM instalado).
