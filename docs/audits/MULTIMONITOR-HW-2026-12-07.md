# Sumi-SDDM 0.7.0 — Pruebas con dos monitores físicos (2026-12-07)

Pruebas que G1 y G2 dejaron abiertas por falta de hardware: desconexión física, ausencia de monitor principal
explícito y `multiMonitor=primary` en hardware real. [G2 · riesgos residuales](STABILITY-SECURITY-PHASE-G2-2026-11-30.md)

## Punto de partida

| Elemento | Valor |
| --- | --- |
| Paquetes | `sumi-sddm` y `sumi-sddm-editor` 0.7.0-1, SDDM 0.21.0-8 |
| Greeter | X11 (`DisplayServer=x11`), `InputMethod=` vacío, sin `xrandr --primary` en `Xsetup` |
| Monitores | DP-3 1920×1080 a 200 Hz, izquierda (0,0) · HDMI-A-1 1920×1080 a 75 Hz, derecha |
| Ajustes | Tema activo, ajustes aplicados, `multiMonitor=all` |
| Greeter de este arranque | PID 973, `ready … primary=true`, sin problemas, 1 inicio de sesión correcto |

Como `Xsetup` no marca ninguna salida como principal, cada prueba con `all` cubre también el caso «sin monitor
principal explícito».

## Antes de cerrar la sesión

- Guarda tu trabajo. Al cerrar Hyprland se cierra también esta sesión de Claude Code. Al volver, abre una terminal
  en `~/Projects/Sumi-SDDM` y ejecuta `claude --continue`.
- Ten esta lista en otro dispositivo o en papel. No hace falta apuntar horas exactas, basta con el orden de los
  pasos: el journal tiene las marcas de tiempo.
- No escribas la contraseña mientras un monitor está desconectado si el campo no muestra claramente el foco.

## Prueba 1 · Desconexión física con el greeter en pantalla

| Paso | Acción | Qué observar | Resultado |
| --- | --- | --- | --- |
| 1.1 | Cierra la sesión de Hyprland | En **ambas** pantallas: fondo, reloj y formulario. Sin clicar, escribe una letra: ¿en qué pantalla aparece? Bórrala. | La letra apareció en HDMI-A-1 sin clicar. |
| 1.2 | Desconecta el cable de **HDMI-A-1** (derecha). Espera 10 s | ¿El greeter sigue en DP-3 sin pantalla negra ni reinicio? ¿El formulario está entero y centrado? Clic en la contraseña y escribe una letra: ¿aparece? Bórrala. | El greeter siguió bien. Problema leve de foco. |
| 1.3 | Vuelve a conectar HDMI-A-1. Espera 10 s | ¿Vuelve el greeter a la derecha con fondo, reloj y formulario bien colocados (sin estirar ni desplazar)? Escribe una letra en cada pantalla tras clicar en ella. Bórralas. | Todo siguió bien. Mismo problema: el foco no cambia de monitor con el ratón. |
| 1.4 | Desconecta **DP-3** (izquierda, la que está en 0,0). Espera 10 s | Lo mismo que en 1.2, ahora en HDMI-A-1. Es el caso más delicado: quizá era la vista con el teclado. | Todo bien. Problema de foco del paso 2: el monitor no devuelve el foco. |
| 1.5 | Vuelve a conectar DP-3. Espera 10 s | Lo mismo que en 1.3. | Igual que 1.3. |
| 1.6 | Inicia sesión con el teclado físico | ¿Hyprland arranca con los dos monitores? | Inició. El journal registra dos intentos fallidos (12:57:18 y 12:57:24) y el correcto a las 12:57:32. |

Notas para cada paso:

- Si al desconectar **no cambia nada** (la otra pantalla sigue igual y el ratón aún puede entrar en la zona del
  monitor quitado), apúntalo: en X11 el servidor puede mantener la salida configurada si ningún programa la
  desactiva. Es un resultado válido y lo comprobaré en el log.
- Un parpadeo breve es aceptable. Una pantalla negra de más de unos segundos o un formulario que desaparece, no.
- Si en 1.1 no hay formulario en una de las pantallas, para y apúntalo: con `all` debería haberlo en ambas.

### Si algo falla

1. Espera 15 s: SDDM vuelve a lanzar el greeter si se cierra.
2. Si sigue sin greeter, entra por la TTY con Ctrl+Alt+F3, inicia sesión y guarda la evidencia:
   `sumi-sddm system log --json > ~/sumi-mm-fallo.json`
   `journalctl -b --since "-30 min" > ~/sumi-mm-journal.txt`
3. Ahí no hay ninguna sesión gráfica que proteger, así que `sudo systemctl restart sddm` devuelve la pantalla de
   inicio. Si el tema sigue sin funcionar, sigue la [recuperación desde TTY](../RECUPERACION.md).

## Evidencia de la prueba 1

- El equipo se reinició antes de la prueba. Greeter PID 967 desde las 12:50:13, con dos vistas: `HDMI-A-0` en
  (0,0) con `primary=true` y `DisplayPort-2` en (1920,0) con `primary=false`. Sin problemas ni avisos de Qt.
- **El orden de X11 es el inverso del físico.** Hyprland coloca DP-3 a la izquierda y HDMI-A-1 a la derecha. El
  servidor X del greeter no tiene configuración y coloca HDMI a la izquierda. En el greeter, el puntero pasa del
  monitor físico derecho al izquierdo moviéndose hacia la derecha.
- **El greeter nunca vio una desconexión.** Entre las 12:50:13 y las 12:57:18 no hay ningún registro de SDDM, de
  Xorg ni del kernel, y al reconectar no aparece ningún «Adding view». En X11 el controlador conserva la salida
  configurada al quitar el cable, y Qt sólo destruye la pantalla si la salida queda sin CRTC ni modo. La vista del
  monitor quitado siguió viva e invisible, con su formulario y, si lo tenía, con el teclado.
- Por eso la ruta de destrucción y creación de vistas no se ejercitó con cables. Para probarla hay que desactivar
  la salida en el servidor del greeter (`xrandr --output … --off`), como hace un escritorio.

### Aclaraciones del autor y conclusión

- En los pasos con problema de foco sólo movió el ratón, sin hacer clic. El tema da el teclado a una pantalla al
  pulsar en ella, no al pasar el puntero, así que **no se reprodujo ningún fallo del tema**.
- Confirmó que el puntero iba en la dirección contraria entre monitores.
- Los dos intentos fallidos fueron errores al teclear.
- Sólo se desconectó el cable de vídeo HDMI. El resultado con DP no cambiaría nada: el greeter tampoco notaría
  la desconexión.
- **Prueba 2 (sin principal explícito): correcta.** Sin `xrandr --primary`, Qt tomó la primera salida
  (`HDMI-A-0`) como principal. Hubo formulario en ambas pantallas y el teclado empezó en la principal.

## Cambios aprobados por el autor (2026-12-07)

| Cambio | Dónde | Estado |
| --- | --- | --- |
| El teclado sigue al ratón: el movimiento real del puntero sobre una pantalla con formulario le da el teclado. Un puntero quieto no lo hace, porque Qt repite eventos de hover sin movimiento y X deja el puntero en cualquier pantalla al arrancar. Con `primary`, la secundaria nunca lo toma. | `Greeter.qml` (`HoverHandler` junto al `PointHandler` de D.1). Pruebas: `tests/py/test_greeter_pointer_focus.py` (dos vistas y dos motores, como SDDM; fallan con el código anterior) y `tst_greeter`. Suite completa: 328 Python, 78 QML y 11 del teclado virtual por renderizador. | Paquetes de prueba `0.7.0-1.1` en `build/test-pointer-focus/out/` (sha256 `b07fa072…` y `5686ffa8…`). Instalados por el autor. |
| Mismo orden que Hyprland, DP como principal, 200 Hz y 75 Hz (en el greeter iban a 60 Hz, el modo preferido) | Bloque marcado al final de `/usr/share/sddm/scripts/Xsetup` (archivo `backup` de pacman: se conserva al actualizar SDDM) | Aplicado por el autor |
| `QSG_USE_SIMPLE_ANIMATION_DRIVER=1` en el greeter, la línea que arregló la shell (Quickshell `79e951f`, Sumi-Shell `a5a1b1b`) | `/etc/sddm.conf.d/20-sumi-greeter-animation.conf` (`GreeterEnvironment`, que nadie más define) | Aplicado por el autor |

Vuelta atrás: `sudo bash build/test-pointer-focus/deshacer.sh`. Restaura `Xsetup` desde
`/root/sumi-sddm-monitores-20261207/`, borra el drop-in y reinstala los paquetes estables `0.7.0-1` de
`build/phase-g2/out/`.

## Validación en el anfitrión (13:28, arranque nuevo)

- Paquetes `0.7.0-1.1` instalados. Bloque de `Xsetup` y drop-in presentes. El tema sigue activo con los ajustes
  aplicados.
- SDDM ejecutó `Xsetup` y el greeter (PID 984) creó `DisplayPort-2` en (0,0) con `primary=true` y `HDMI-A-0` en
  (1920,0) con `primary=false`. Es el mismo orden que Hyprland. Ambas vistas registraron `ready`, sin problemas ni
  avisos de Qt.
- Inicio de sesión al primer intento (13:28:44), sin fallos.
- El autor confirma que todo funciona: el orden de los monitores, el teclado que sigue al ratón y las animaciones.

## Pruebas restantes (con 0.7.1 instalada)

El greeter está en la consola 2 (Ctrl+Alt+F2). La TTY de pruebas es la 3 (Ctrl+Alt+F3). Desde la TTY,
`build/test-multimon/pantalla.sh` apaga o enciende una salida en el X del greeter, como haría un escritorio. Así
SDDM quita o crea la vista de verdad. Uso: `bash ~/Projects/Sumi-SDDM/build/test-multimon/pantalla.sh off-dp`
(pide la contraseña de `sudo`). Al volver al greeter, espera unos segundos antes de observar.

### Ronda A · `multiMonitor=primary`

| Paso | Acción | Qué observar | Resultado |
| --- | --- | --- | --- |
| A.1 | Cierra la sesión | DP-3 (izquierda) con formulario. HDMI (derecha) sólo con fondo y reloj. | Correcto: formulario en DP-3 y las letras van a DP-3. |
| A.2 | Sin clicar, escribe una letra. Mueve el ratón a HDMI, haz clic allí y escribe otra | Ambas letras aparecen en DP-3: la secundaria nunca se queda el teclado. Bórralas. | Correcto. |
| A.3 | TTY: `pantalla.sh off-dp`. Vuelve con Ctrl+Alt+F2 | HDMI es la única pantalla: debe mostrar el formulario. Escribe una letra sin clicar. | HDMI queda como única pantalla. `pantalla.sh` 13:51:30: `off-dp` ok. |
| A.4 | TTY: `pantalla.sh on-dp`. Vuelve | DP-3 recupera el formulario, HDMI vuelve a sólo fondo y reloj. Escribe una letra sin clicar: debe ir a DP-3. | **Fallo.** `on-dp` ok (13:52:12) y SDDM creó una vista nueva para `DisplayPort-2` con `primary=true`. Pero DP-3 y HDMI mostraron el formulario y lo escrito se repartía entre las dos. |
| A.5 | Inicia sesión | Entra a la primera. | Inició con el mismo reparto de teclas. El inicio de sesión fue correcto (13:53:45). |

Primer intento de A.3 desde la TTY: `xrandr` falló al configurar el CRTC. X sólo cambia pantallas con su consola
activa, así que el script ahora cambia él solo a la consola del greeter (`chvt`) antes de ejecutarlo.

#### Análisis de A.4

- SDDM 0.21 fija `primaryScreen` una sola vez, al crear cada vista, y no lo actualiza después
  ([GreeterApp.cpp](https://github.com/sddm/sddm/blob/v0.21.0/src/greeter/GreeterApp.cpp#L193)). Con un cambio de
  principal en caliente, el valor de cada vista puede quedar desfasado.
- Con dos vistas que se creen dueñas del teclado en `primary`, cada una lo recupera al perderlo
  (`onActiveChanged` de D.1). El teclado salta de una a otra y lo escrito queda repartido.
- **El registro no permite saber cuál de los dos valores falló.** Puede ser el `primary` desfasado o el recuento de
  pantallas de la vista HDMI. La vista no registraba su estado después de `ready`.

#### Cambios en el tema tras A.4

- `Main.qml` decide la principal en vivo. Qt mantiene la principal la primera de `Qt.application.screens`, que se
  actualiza al añadir o quitar pantallas y al cambiar la principal
  ([QQuickApplication](https://github.com/qt/qtdeclarative/blob/v6.12.1/src/quick/util/qquickapplication.cpp#L232-L234)).
  El valor de SDDM queda como respaldo cuando la vista aún no conoce su pantalla. Prueba:
  `tests/py/test_greeter_live_primary.py`, que da a las dos vistas el mismo `primaryScreen` y falla con el código
  anterior.
- El teclado ya no se recupera sin límite. Tras tres intentos seguidos, la vista deja de insistir hasta que pasen
  3 s de calma y registra `keyboard reclaim paused`. Prueba: `tst_greeter`.
- Cada vista registra `sumi-sddm: view screen=… screens=… primary=… form=… keyboard=…` al arrancar y cuando cambia
  alguno de esos valores. Sólo incluye nombres de salida y recuentos.
- El smoke real con dos pantallas offscreen pasa en los dos renderizadores. La suite completa también.

#### Repetición de A con el paquete de prueba `0.7.1-1.1` (14:18–14:27)

| Momento | Registro de las vistas | Observación del autor |
| --- | --- | --- |
| Arranque | DP: `primary=true form=true keyboard=true`. HDMI: `primary=false form=false keyboard=false` | A.1 correcto |
| `off-dp` (14:19:36) | HDMI: `screens=1 primary=true form=true keyboard=true` | HDMI única pantalla, con formulario |
| `on-dp` (14:25:55) | HDMI: `screens=2 primary=false form=false keyboard=false`. Vista nueva de DP: `primary=true form=true keyboard=true` | Las dos pantallas muestran el formulario y lo escrito aparece en ambas |

**Conclusión: el fallo de A.4 era del script de prueba, no del tema.** Tras `off-dp`, X dejó HDMI en (0,0). `on-dp`
encendió DP también en (0,0) sin devolver HDMI a (1920,0). `pantalla.log` lo muestra: `DisplayPort-2 …+0+0` y
`HDMI-A-0 …+0+0`. Los dos monitores mostraban la misma zona, en espejo, y por eso lo escrito «aparecía en ambos».
El registro confirma que sólo la vista de DP tenía formulario y teclado. La foto del autor (14:26) muestra la misma
imagen en los dos monitores. Lo mismo explica el primer intento de A.4, con el código anterior.

**Tercera repetición con el script corregido (14:32–14:34): ronda A verificada por el autor.** `off-dp` dejó HDMI
sola con formulario y teclado. `on-dp` devolvió DP a (0,0) y HDMI a (1920,0), con la vista nueva de DP como única con
formulario y teclado (`HDMI … primary=false form=false keyboard=false`). Inicio de sesión correcto a las 14:34:45,
tras un intento fallido a las 14:34:41.

Ahora `on-dp` y `on-hdmi` restauran la distribución completa, y el log guarda las pantallas antes y después de cada
orden.

Los cambios en el tema no corrigen lo que se vio en A.4. Siguen siendo útiles:

- El diagnóstico de vistas permitió llegar a esta conclusión.
- La principal en vivo cubre un cambio de principal sin pantallas nuevas ni quitadas, por ejemplo `xrandr --primary`
  con el greeter abierto. Ahí el valor fijo de SDDM dejaría el formulario en la pantalla equivocada con `primary`.
- El límite de recuperaciones evita el salto del teclado si dos vistas llegaran a creerse dueñas.

### Ronda B · `multiMonitor=all`

| Paso | Acción | Qué observar | Resultado |
| --- | --- | --- | --- |
| B.1 | Cierra la sesión | Formulario en las dos pantallas. | Correcto. Arranque 14:36:41: DP `form=true keyboard=true`, HDMI `form=true keyboard=false`. |
| B.2 | Mueve el ratón a HDMI y escribe una letra | Aparece en HDMI (el teclado sigue al ratón). | Correcto: la letra aparece en HDMI sin clicar. |
| B.3 | TTY: `pantalla.sh off-hdmi` (la pantalla que tenía el teclado). Vuelve | Sólo DP-3, con formulario, sin pantalla negra. Escribe una letra sin clicar: debe aparecer en DP-3. | Correcto. `off-hdmi` (14:38:37): la vista de HDMI desaparece y DP queda con `screens=1 form=true keyboard=true`. Las letras van a DP-3. |
| B.4 | TTY: `pantalla.sh on-hdmi`. Vuelve | HDMI vuelve con su formulario bien colocado. Mueve el ratón entre pantallas y escribe en cada una. | Correcto. `on-hdmi` (14:39:10): SDDM crea una vista nueva para HDMI en (1920,0), `form=true keyboard=false`. Las dos pantallas tienen su propio formulario, independiente del otro (foto 14:40: DP con Login Edge compacta, HDMI con la contraseña). |
| B.5 | Inicia sesión | Entra a la primera. | Inicio de sesión correcto a la primera (14:40:36). |

Si el greeter se cierra o queda en negro: espera 15 s. Si no vuelve, `pantalla.sh on-dp` y `pantalla.sh on-hdmi` desde
la TTY. Como último recurso, `sudo systemctl restart sddm` (sin sesiones abiertas no se pierde nada).

## Conclusión

- **Rondas A y B verificadas en hardware.** Con `primary` y con `all`, el greeter sobrevive a la desaparición y
  la vuelta de una salida, incluida la principal. SDDM destruye y crea las vistas y el formulario y el teclado
  quedan en la pantalla correcta. `system log` no registra problemas en los tres greeters del arranque.
- Desconectar el cable no quita la pantalla en X11, porque el servidor conserva la salida configurada. La vista
  sigue viva aunque no se vea. El teclado sigue al ratón, así que basta con moverlo a la pantalla visible.
- El fallo aparente de A.4 era el espejo que provocaba el script de prueba (ver arriba).
- Quedan fuera de este equipo el escalado fraccional en un greeter Wayland, PAM lento real, el diálogo de polkit
  prolongado y la memoria del editor en una sesión larga.

