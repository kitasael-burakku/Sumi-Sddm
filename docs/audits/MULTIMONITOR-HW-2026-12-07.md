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

## Pruebas siguientes

- **Prueba 2 · Sin principal explícito:** correcta (ver arriba).
- **Desconexión que el greeter sí ve:** desactivar una salida en el X del greeter con `xrandr --off` desde la TTY.
- **Prueba 3 · `multiMonitor=primary`:** requiere `config set multiMonitor=primary` y `system apply` (pkexec). Se
  hará tras la prueba 1 y con tu aprobación, y al terminar se volverá a `all`.
