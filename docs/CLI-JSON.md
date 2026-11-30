# Contrato JSON de `sumi-sddm` (api 1)

Lo que un programa (Settings de Sumi Shell u otro) puede esperar de `sumi-sddm … --json`. Las pruebas de
`tests/py/test_contract.py` fijan estos campos. Un cambio incompatible sube `api`; añadir campos, no.

## Reglas generales

- **Cómo se lanza.** Siempre con `argv` (nunca a través de un shell) y con verbos fijos. Los valores van en
  un solo argumento `CLAVE=VALOR`, y la CLI los valida de forma estricta aunque el cliente ya lo haya hecho.
- **Salida estándar.** Un único objeto JSON:

  ```json
  {"ok": true,  "api": 1, ...}
  {"ok": false, "api": 1, "code": "<código>", "error": "<texto para la terminal, en español>",
   "message": "<the same for an interface, in English>", "fields": [{"key": "…", "message": "…"}], ...}
  ```

- **Mensajes de error** (desde 0.6.1; `api` sigue en 1 porque sólo se añaden campos):
  - `error`: el texto de siempre, en español; es lo que se ve en la terminal.
  - `message`: el mismo en **inglés**, de una línea, para interfaces. Siempre está: si un error no trae el suyo,
    es el genérico de su `code`. Un cliente debe enseñar `message` y, si falta (una CLI anterior), `error`.
  - `fields` (sólo si el error es de claves concretas, p. ej. `config set`): `[{key, message}]`, con el mensaje
    **sin** el nombre de la clave, para enseñarlo junto a su campo. En `config set` es todo o nada: si una pareja
    falla no se escribe ninguna, y `fields` las lista todas. Una clave desconocida también va en `fields`.
  - Los errores del helper de root (`system …`) llegan con su `error` en español y `message` en inglés por
    código; sus detalles (`problems`…) pasan tal cual.
  - Ante un error interno del helper, su ejecución directa escribe la traza en su propio stderr. La CLI
    captura ese canal y, si el helper respondió con JSON válido, devuelve el diagnóstico `internal` sin
    reenviar la traza. Si falta una respuesta, el diagnóstico puede incluir la última línea capturada.

- **Códigos de salida.**
  - `0`: correcto.
  - `1`: error con JSON, o `system log` con `ok: true` si el arranque consultado tiene incidencias en Sumi.
  - `2`: uso incorrecto. Cuando el error lo detecta el analizador de argumentos (orden o argumento que no
    existe, `--expect` mal formado), sale texto en la salida de errores y **no hay JSON**. Un cliente con
    verbos fijos no debería verlo nunca.
- **`code` es estable; `error` y `message` no.** No conviene analizar su texto. Pueden aparecer códigos nuevos
  (como `timeout` e `internal` desde el bloque 1 de estabilidad): un cliente enseña `message` si no conoce el código.
- **Siempre JSON.** Con `--json`, toda salida con código 0 o 1 es un único objeto JSON, también ante un fallo no
  previsto de la propia CLI (`code: "internal"`, con la traza en el stderr de la CLI). Los errores de uso de
  argparse (salida 2) se imprimen como texto por stderr.

| `code` | Significado | Qué hacer |
|---|---|---|
| `invalid` | valor, clave o archivo no válidos (también un `theme.conf.user` roto). Con `fields` si son claves | enseñar `message`; cada `fields[]` junto a su campo |
| `conflict` | `--expect` no coincide: otro cambió la configuración. Lleva `stamp` (la actual). En `install`/`uninstall`: `~/.local/bin/sumi-sddm` no es nuestro | recargar `config show` y avisar |
| `busy` | otra operación tiene el bloqueo (más de 5 s) o ya hay una ventana `try` abierta | reintentar más tarde |
| `missing` | falta algo necesario: copia `.prev`, `fc-list` | enseñar `message` |
| `io` | error del sistema de archivos (permisos, enlace simbólico donde no debe haberlo) | enseñar `message` |
| `render` | la vista previa no se pudo generar | enseñar `message` |
| `unsupported` | orden de desarrollo en la copia instalada, o `install` fuera del repositorio | — |
| `usage` | operación desconocida | — |
| `denied` | `system …`: pkexec no ejecutó el helper; no se cambió nada. Lleva `reason`: `cancelled` (pkexec dice con certeza que se cerró el diálogo), `notAuthorized` (cancelada **o** no concedida: pkexec no lo distingue; con el agente de KDE, pulsar Cancelar llega así), `noAgent` (no hay agente de polkit en la sesión: no se pudo ni pedir la contraseña) | `cancelled` y `notAuthorized`: aviso, sin afirmar que la persona canceló si es `notAuthorized`; `noAgent`: error con `message` |
| `probe` | `system …`: el tema no superó la prueba con el greeter real como `sddm`; no se cambió nada. Lleva `problems` | enseñar `message` y `problems` |
| `timeout` | Un programa externo no respondió a tiempo (`journalctl`, `fc-list`, AccountsService o `pkexec`/el helper). En una mutación, tras 600 s, `notStarted` confirma que la CLI sin privilegios detuvo `pkexec` antes de iniciar el helper. `unknown` indica que la operación pudo empezar. Si no se pudo detener el proceso, la CLI espera hasta 15 min más su respuesta y, si vence ese plazo, añade `helperRunning: true`. | Mostrar el resultado documentado en [Estados desconocidos y recuperación](#estados-desconocidos-y-recuperación). |
| `internal` | fallo no previsto de `sumi-sddm` o del helper. No se oculta: la traza va a la salida de errores. La operación no se confirma | enseñar `message`; en `system …`, volver a leer `system status` |

## Huella y concurrencia

- **`stamp`** es la huella de la configuración preparada: `theme.conf.user` más las copias del wallpaper.
  Son 32 caracteres hexadecimales.
  - La devuelven `config show`, `preview` y todas las escrituras.
  - Cambia con cualquier escritura, sea de la CLI o a mano.
  - No cambia al leer ni con una escritura que no cambia nada.
- **Escrituras.** Son `config set|unset|reset|restore` y `wallpaper set|clear`. Aceptan `--expect STAMP`:
  con el bloqueo tomado, si la huella ya no es esa, no escriben y responden `code: "conflict"`.
- **Bloqueo.** Toda escritura toma `flock` sobre `~/.config/sumi-sddm/.lock`. Las lecturas que devuelven
  `stamp` toman el bloqueo compartido, así que valores y huella son siempre una foto coherente.
- **Vistas previas.** Se hacen de una en una: hay un bloqueo propio en la caché.

## Órdenes

| Orden | Respuesta `ok: true` (además de `ok` y `api`) |
|---|---|
| `version --json` | `version` (del proyecto, `VERSION`), `schema` (versión del esquema), `kind`: `"checkout"`, `"user"` o `"system"` (el paquete, `/usr/bin/sumi-sddm`). Puede haber valores nuevos: no hacer un `switch` cerrado |
| `config schema --json` | `version`, `section`, `groups: [{id, label, …}]`, `keys: [{key, group, type, default, label, help?, min?, max?, step?, values?, …}]` |
| `config show --json` | `version`, `path`, `stamp`, `values: {clave: {value, default, set}}`, `warnings: [{key, message}]` (mensajes en inglés, para la UI) |
| `config get CLAVE --json` | `key`, `value`, `set` |
| `config path --json` | `path` |
| `config fonts --json` | `families: [{family, system}]`. `system: false` = sólo en tu `$HOME`: el greeter (usuario `sddm`) no la verá |
| `config validate [ARCHIVO] --json` | `path`, `keys` |
| `config set CLAVE=VALOR… [--expect S] --json` | `stamp`. Todo o nada; `VALOR` vacío = quitar la clave |
| `config unset CLAVE… [--expect S] --json` | `stamp` |
| `config reset [--expect S] --json` | `stamp`. Deja la copia en `theme.conf.user.prev` |
| `config restore [--expect S] --json` | `stamp` |
| `wallpaper set ARCHIVO [--expect S] --json` | `background` (la ruta gestionada puede variar al reemplazar una imagen), `width`, `height`, `kind`, `bytes`, `stamp` |
| `wallpaper clear [--expect S] --json` | `stamp` |
| `avatar info --json` | `iconFile` (AccountsService), `exists`, `readableBySddm`, `faceIcon`, `homeOpenToOthers`, `sddmUses` (lo que verá la pantalla de inicio; "" = iniciales) |
| `avatar set ARCHIVO --json` | lo de `info`, más `source` ({kind, width, height}) y `size` (lado del PNG cuadrado enviado: 512, 384 o 256) |
| `avatar clear --json` | `iconFile` |
| `wallpaper info --json` | `background`; si hay imagen, además `file`, `width`, `height`, `kind`, `bytes` |
| `preview [--scenario S] [--size AxH] [--out PNG] [--backend auto\|opengl\|software] --json` | `png`, `scenario`, `size`, `stamp` (de la configuración con la que se generó) y `backend` (el que se usó: `auto` prueba OpenGL y, sin contexto gráfico, software, sin blur ni sombras) |
| `install --status --json` | `launcher`, `installed`, `release`, `foreign` |
| `install --user --json` | `version`, `release`, `launcher`, `previous`, `removed` |
| `uninstall --user --json` | `removed`, `kept` (la configuración, que no se borra) |

| `system log [--boot N] --json` | `boot`, `greeters: [{pid, time, theme, sumi, ok, ready, problems}]` (sólo los del usuario `sddm`), `sumiOk`, `logins: {succeeded, failed}`, `informationMessages`, `requests`, `sessions`, `expectCustom`, `configTime` (cuándo cambió por última vez lo aplicado, `null` si no se sabe). Cada greeter de Sumi incluye `config`, `customChecked` y `avatarWarnings`. |
| `system status --json` | `installed` (tema Sumi), `version`, `activeTheme`, `decidedBy` (archivo que lo decide), `active` (Sumi seleccionado en la configuración de SDDM), `applied` ({archivo: sha256}), `inSync` (lo aplicado coincide con lo guardado; **`null`** si no se pudo comparar), `stamp`, `previousTheme`, `lastChange`. `configError: {code, error, message}` señala un problema al leer los ajustes del usuario. `appliedError` señala un problema al leer los del tema instalado. |
| `system apply --json` | `changed`, `probe` (`{ok, problems, ready, expectCustom, avatarWarnings}`: un avatar de cualquier usuario que no carga no hace fallar la prueba previa, sólo se cuenta), `applied`, `backup` (si cambió: el id de la instantánea del estado anterior), `snapshot` (id del estado nuevo), `stamp` (de lo enviado) |
| `system reset \| rollback \| activate \| deactivate [TEMA] \| probe --json` | `changed`, `backup`, y `activeTheme`/`previousTheme`/`probe`/`restored` según el verbo. `rollback` lleva `restored` (id del estado repuesto), `backup` (id del estado del que se viene, que se conserva) y `canRollback` (si queda otro paso atrás) |

`system log` evalúa todas las ejecuciones de Sumi en el arranque consultado. Puede devolver salida `1`,
`ok: true` y `sumiOk: false` por una incidencia anterior del mismo arranque. Para evaluar un greeter
concreto, busca su PID en `greeters` y revisa `ok`, `ready` y `problems`. Una salida `1` con `ok: false`
indica un error de la consulta. Si hay registros pero ninguno corresponde a Sumi, la consulta devuelve
`0` y `sumiOk: false`.

Cada greeter de Sumi lleva `config: "same"` cuando corresponde comparar `custom` con la configuración
aplicada actual (`customChecked: true`). `changedAfter` indica que se aplicó otra configuración después
del arranque del greeter. `unknown` indica que falta una hora fiable. `none` indica que el código carece de
un `custom` esperado, por ejemplo si la configuración aplicada resulta ilegible. En los tres últimos casos,
`customChecked` es `false`. Los avisos QML, los fallos de carga y la falta de `ready` cuentan siempre.
`avatarWarnings` cuenta los avatares que se sustituyeron por iniciales, sin rutas ni nombres. Los nombres
de usuario se omiten del resumen.

Los siguientes campos son compatibles con API 1. Los clientes pueden consultar su presencia y usar textos
neutrales con respuestas anteriores.

- `displayManager.selected` es el nombre de unidad que systemd resuelve para `display-manager.service`, o
  `""` si la unidad está ausente o enmascarada. `null` significa que la selección no se pudo comprobar.
- `displayManager.sddmInstalled` indica que existe el binario de SDDM. `sddmEnabled` refleja la habilitación
  persistente o en tiempo de ejecución de la unidad. `sddmRunning` se basa en el estado de la unidad y su PID
  principal. Los dos últimos admiten `null` si la respuesta no es concluyente.
- `themeDir` es el `ThemeDir` en disco, o `null` si no se pudo determinar. `activeTheme` es el nombre
  configurado en `Current`. `active` indica que ese nombre y directorio seleccionan el tema Sumi del paquete.
  Con `themeSelectionKnown: false`, `active` es `null` y `activeTheme` puede ser `null`. Si varios archivos
  indican el mismo tema y su orden es ambiguo, `decidedBy` es `null` aunque se conozca el valor.
- `greeterPending: true` significa que un greeter vivo de SDDM arrancó con otro tema o antes del último
  cambio de los archivos aplicados. `false` significa que los greeters observados arrancaron con Sumi después
  de esos cambios. `null` cubre la ausencia de un greeter verificable, el tiempo de cambio ambiguo y los
  casos en que Sumi no está seleccionado para un SDDM en ejecución. Es una observación del proceso y de
  los archivos. El resultado del QML se consulta con `system log`.
- `apply`, `activate` y `deactivate` añaden `displayManager` al éxito. `activate` añade `message` para la
  interfaz. Seleccionar Sumi sólo modifica la configuración del tema de SDDM y funciona con el servicio detenido.

Campos que puede llevar cualquier respuesta de `system …` que cambia algo (todos opcionales, desde el bloque 1):

| Campo | Significado |
|---|---|
| `warnings` | `[texto en inglés]`: el cambio está hecho y registrado, pero algo secundario falló (p. ej. no se pudo borrar el diario de la transacción; la siguiente operación lo limpia) |
| `pruned` | ids de instantáneas del historial que se borraron por los límites (32 instantáneas y 512 MiB de bloques únicos); la cadena del estado actual es lo último en podarse y el estado activo nunca. Si lo protegido ya supera el presupuesto, va un aviso en `warnings` |
| `recovered` | `{action, verb, transaction}`: antes de este verbo se terminó una operación interrumpida. `action`: `completed`, `reverted`, `kept` (no se pudo reponer: se guardó tal cual en el historial) o `quarantined` (diario ilegible, apartado) |
| `stateQuarantined` | `deactivate TEMA` encontró `state.json` dañado: lo apartó con este nombre y siguió con uno nuevo |
| con `ok: false` → `reverted` | el cambio llegó a empezar, falló y se repuso lo anterior: **no ha cambiado nada** |
| con `ok: false` → `incomplete` | el cambio falló y ni siquiera se pudo reponer lo anterior; `transaction` es su id. La siguiente operación del helper lo completa o lo deshace. Volver a leer `system status` |
| con `ok: false` → `outcome: unknown` | la CLI no recibió una confirmación fiable del resultado, por timeout, error de ejecución o respuesta contradictoria. Volver a leer el estado antes de reintentar. |
| con `ok: false` → `noHistory` | `rollback` sin ningún estado anterior (`code: missing`); no se tocó nada |
| con `ok: false` → `stateDamaged` / `nospace` | `state.json` ilegible, o no hay espacio: se detectó antes de tocar nada |

Las órdenes `system` que cambian algo pasan por `pkexec /usr/lib/sumi-sddm/sumi-sddm-helper`, que pide la
contraseña de un administrador cada vez (Fase 5). `system status` no necesita privilegios.

### Estados desconocidos y recuperación

En `system status`, un campo `null` expresa una observación indeterminada. Muestra un estado neutral y
conserva esa distinción frente a `false` o `""`. El estado público muestra lo observable en disco y en los
procesos, y el historial privado puede requerir privilegios.

Con `outcome: "notStarted"` puedes informar que la operación se canceló antes de empezar. Con
`outcome: "unknown"`, vuelve a leer `system status` y comprueba los ajustes aplicados, la selección y el
historial antes de ofrecer un reintento. Si `helperRunning` es `true` o recibes `busy`, espera a que
el helper suelte el bloqueo. Una vez libre, `sudo /usr/lib/sumi-sddm/sumi-sddm-helper status` muestra si
quedó `pendingTransaction`. Si quedó una transacción pendiente, ejecuta `system probe` con autorización
para que el helper intente recuperarla. Revisa `recovered` y vuelve a consultar el estado antes de aplicar
más cambios. [Recuperación](RECUPERACION.md#4-si-una-operación-se-interrumpió-o-el-estado-está-dañado)

`try --yes` no tiene JSON: abre una ventana y devuelve el código de salida del greeter. `config edit` tampoco: es
interactivo (abre `$VISUAL`/`$EDITOR`). Un programa debe usar `config set|unset` con `--expect`.

## Cómo encontrar la CLI

Desde la 0.5.0 el paquete instala la CLI en `/usr/lib/sumi-sddm/` con el lanzador `/usr/bin/sumi-sddm`
(`kind: "system"`). Sin el paquete, `install --user` copia la CLI, el tema y el arnés a
`$XDG_DATA_HOME/sumi-sddm/releases/<versión>-<marca>/` y deja el lanzador `~/.local/bin/sumi-sddm`, un script y
no un enlace. Si están las dos, gana la que vaya antes en el `PATH` (normalmente `~/.local/bin`, la copia de
usuario: útil para desarrollar; `uninstall --user` vuelve a la del paquete). Un cliente busca `sumi-sddm` en el
`PATH` y comprueba que `version --json` responda con `api == 1`. Si no la encuentra, la función no está
disponible; nada más depende de ella.
