# Sumi SDDM — recuperación

Si la pantalla de inicio de sesión de Sumi no funciona bien (no deja escribir, se queda en blanco, no responde),
**no hace falta reinstalar nada**: basta con volver al tema anterior.

## 1. Desde una consola de texto (TTY)

1. En la pantalla de inicio, pulsa **Ctrl+Alt+F3**. Si no responde, prueba con F2 a F6.
2. Inicia sesión con tu usuario y contraseña.
3. Ejecuta:

   ```sh
   sudo /usr/lib/sumi-sddm/sumi-sddm-helper deactivate
   ```

   Repone el tema que había antes de activar Sumi (lo guarda el helper al activar). Para elegir otro tema
   instalado:

   ```sh
   sudo /usr/lib/sumi-sddm/sumi-sddm-helper deactivate orbital
   ```

4. Vuelve a la pantalla gráfica con **Ctrl+Alt+F1** (o F2/F7). Sólo verás el tema repuesto la próxima vez que
   aparezca la pantalla de inicio. Para forzarlo ya, `sudo systemctl restart sddm` **cierra todas las sesiones
   gráficas abiertas**.

## 2. Sin el helper (a mano)

En `/etc/sddm.conf`, que es el archivo que SDDM lee al final y el que manda, cambia la línea de `[Theme]`:

```ini
[Theme]
Current=orbital
```

Tras retirar el paquete, puedes usar la misma edición para elegir otro tema instalado. Un `Current=` vacío
selecciona el tema integrado de SDDM y prevalece sobre los valores de `sddm.conf.d`.

`sudo nano /etc/sddm.conf` vale. El helper guarda el archivo tal como estaba la primera vez que lo tocó en
`/var/lib/sumi-sddm/sddm.conf.original` (se escribe una sola vez y nunca se sobrescribe ni se poda). Las versiones
hasta la 0.6.5 lo guardaban en `/var/lib/sumi-sddm/backups/*-activate-*/sddm.conf`, que sigue ahí.

Si antes **no había** `/etc/sddm.conf` (en muchas instalaciones sólo existen los de `/usr/lib/sddm/sddm.conf.d/`),
`sddm.conf.original` queda vacío, y `state.json` lo dice en `originalSddmConf.existed: false`. Desde la versión que
incluye el bloque 1.3, `deactivate` repone esa ausencia (borra el archivo) en vez de dejar uno vacío. Distingue los
tres casos: no existía (se borra), existía vacío (queda vacío) o tenía contenido (se repone byte a byte). Con un
estado de antes (o migrado de 0.6.5), en el que una copia vacía no dice si el archivo existía, se repone un archivo
vacío, que para SDDM es lo mismo. A mano: si `existed` es `false`, `sudo rm /etc/sddm.conf`.

## 3. Si sólo falla tu configuración

Si el tema funciona sin tu configuración pero no con ella, puedes quitarla o volver a la anterior sin desactivar
Sumi:

```sh
sudo /usr/lib/sumi-sddm/sumi-sddm-helper reset      # quita theme.conf.user y tu wallpaper del tema
sudo /usr/lib/sumi-sddm/sumi-sddm-helper rollback   # vuelve a lo aplicado antes del último cambio
```

`rollback` va **en cadena**: si aplicaste A, luego B, C y D, el primero te deja en C, el segundo en B, el tercero en
A, y el cuarto responde que no hay estados anteriores sin tocar nada. No crea copias nuevas al volver, así que no
puede «rebotar» entre dos estados. Si después de volver atrás aplicas algo nuevo, eso cuelga del estado al que
volviste: los posteriores (C y D en el ejemplo) siguen guardados en el historial, pero `rollback` ya no pasa por
ellos (no hay «rehacer»).

El historial tiene un límite doble: 32 estados y 512 MiB de contenido **único** (un wallpaper repetido en diez
estados cuenta una vez). Al podar se borran primero las ramas abandonadas y los registros de `sddm.conf`, luego
los estados más antiguos de la cadena; nunca el estado activo, la copia de la activación vigente ni
`sddm.conf.original`. Lo podado se indica en la respuesta (`pruned`); si lo protegido ya supera el presupuesto, se
avisa (`warnings`) en vez de borrarlo. `backups/` de versiones anteriores no cuenta ni se borra.

Espacio que necesita una operación, además del historial: en el sistema de archivos del tema, el tamaño de los
archivos nuevos (como mucho un wallpaper de 40 MiB y la configuración); en el de `/var/lib/sumi-sddm`, los
bloques nuevos (otros 40 MiB como mucho) y, durante la comprobación de la imagen, una copia temporal suya. El helper
exige ese espacio más 1 MiB antes de escribir nada.

## 4. Si una operación se interrumpió o el estado está dañado

- **Interrupción** (apagón, kill, disco lleno a mitad): el helper escribe antes un diario
  (`/var/lib/sumi-sddm/transaction.json`). La siguiente operación del helper, sea cual sea, mira lo que hay de
  verdad en el tema y en `/etc/sddm.conf` y la completa o la deshace antes de hacer lo suyo (`recovered` en la
  respuesta). Basta con, por ejemplo, `sudo /usr/lib/sumi-sddm/sumi-sddm-helper probe`. Si la respuesta a la
  operación fallida decía `reverted`, no cambió nada; si decía `incomplete`, ejecuta cualquier verbo para terminarla.
- **`state.json` dañado**: `apply`, `reset`, `rollback` y `activate` se niegan antes de tocar nada. Para volver a
  otro tema igualmente: `sudo /usr/lib/sumi-sddm/sumi-sddm-helper deactivate orbital` (con un tema concreto), que
  aparta el archivo dañado como `state.json.damaged-*` y empieza uno nuevo. También puedes apartarlo tú
  (`sudo mv /var/lib/sumi-sddm/state.json /var/lib/sumi-sddm/state.json.viejo`): se pierde sólo la posición en el
  historial y el tema anterior a la activación, no los estados guardados.
- `sudo /usr/lib/sumi-sddm/sumi-sddm-helper status` (como root) indica también si queda una transacción pendiente
  (`pendingTransaction`). Tras un timeout con resultado desconocido, espera si el helper sigue ocupado y
  comprueba el estado y el historial antes de reintentar. Si ves un diario pendiente, ejecuta `probe` y revisa
  el resultado de la recuperación antes de aplicar más cambios.

### Cuándo se migra el historial de 0.6.5

La primera vez que 0.7.0 hace una operación que **prepara el estado** (`apply`,
`reset`, `rollback`, `activate` o `deactivate`) importa `backups/` a `history/` (`state.json` pasa a `format: 2`).
Pasa aunque la operación no cambie nada (un `apply` que responde `changed: false` también migra). `probe` y
`status` **no** migran: `probe` sí termina una transacción interrumpida, pero no toca el historial legado.
Los manifiestos dañados o con fecha inválida se conservan en `backups/` y quedan registrados en `migrated.skipped`.
Un `state.json` de un formato futuro se conserva y bloquea las operaciones que preparan el historial. Usa la
versión que lo creó para operar sobre ese historial.

## 5. Volver a 0.6.5-1 (o alternar versiones)

Cada versión administra sus respaldos de forma distinta. Para volver al estado anterior a 0.7.0 hace
falta reinstalar los paquetes 0.6.5-1 y restaurar una copia de los datos de antes de la actualización.

- 0.6.5 no entiende `history/`, `blobs/` ni los campos nuevos de `state.json`; los ignora y los deja ahí.
- Su `deactivate` ya no puede reponer `/etc/sddm.conf` byte a byte (no conoce `activateBlob`): sólo cambia o quita
  la línea `Current`.
- Vuelve a escribir sus respaldos en `backups/` y los **poda a 8**, así que puede borrar respaldos antiguos que la
  versión nueva ya había importado (siguen en `history/`).
- Su `rollback` vuelve a alternar entre dos estados.
- Lo que se aplique con 0.6.5 después de la migración **no** entra en el historial nuevo al volver a actualizar
  (queda sólo en `backups/`; no hay reimportación automática).
- Si los ajustes locales apuntan a un fondo de reemplazo con nombre `user-<id>.<ext>`, 0.6.5-1 puede
  leerlo, pero para aplicarlo vuelve a seleccionarlo desde `wallpaper set` con la CLI antigua. Guarda una copia
  del fondo y de `~/.config/sumi-sddm` antes de hacerlo.

Para una vuelta atrás **completa**, hace falta una copia hecha antes de actualizar (como root):

```sh
# antes de instalar la versión nueva
sudo tar -C / -cpf /root/sumi-antes.tar var/lib/sumi-sddm usr/share/sddm/themes/sumi/theme.conf.user \
    usr/share/sddm/themes/sumi/backgrounds etc/sddm.conf      # (omite lo que no exista)
sudo tar -tf /root/sumi-antes.tar
sudo tar -C / --compare -f /root/sumi-antes.tar
# para volver, verifica la copia y reinstala los paquetes
sudo pacman -U sumi-sddm-0.6.5-1-any.pkg.tar.zst sumi-sddm-editor-0.6.5-1-any.pkg.tar.zst
# Si sólo tenías el tema, omite el paquete del editor.
```

Para restaurar el estado administrativo completo, aparta primero en un lugar privado el estado actual, los
fondos aplicados y su configuración, así como `/etc/sddm.conf`. Después extrae la copia verificada con
`sudo tar -C / -xpf /root/sumi-antes.tar`. Si antes faltaba alguno de esos archivos, deja ese destino ausente.
Conserva los archivos apartados hasta verificar la recuperación. El respaldo de configuración de usuario
(`~/.config/sumi-sddm/`) se restaura por separado.

## Qué no puede pasar

- **El tema no toca la autenticación.** No modifica PAM ni las contraseñas: si el tema falla, tu usuario y tu
  contraseña siguen igual y funcionan en la TTY.
- **Un error de carga no te deja fuera.** Si el QML de Sumi ni siquiera carga, SDDM pasa solo a su tema interno y
  se puede iniciar sesión.
- **El helper no reinicia SDDM.** Activar o desactivar sólo cambia qué tema se verá la próxima vez.
