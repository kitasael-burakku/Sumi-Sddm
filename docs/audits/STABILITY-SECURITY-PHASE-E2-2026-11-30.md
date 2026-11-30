# Sumi-SDDM — E2 · Detección del gestor e integración

30 de noviembre de 2026 · Base `2531214` · API 1 · `VERSION=0.6.5`

E2 resuelve L6 del [informe original](STABILITY-SECURITY-AUDIT-2026-11-29.md) y corrige cómo Sumi Settings y
Sumi Shell interpretan las respuestas del sistema. Aplicar ajustes y seleccionar el tema sigue disponible
con SDDM detenido o con otro gestor seleccionado. SDDM carga los ajustes aplicados al abrir su siguiente
greeter.

## Hallazgos y correcciones

| Severidad | Hallazgo | Reproducción y corrección |
| --- | --- | --- |
| Baja | L6 · La activación confundía el tema seleccionado con el gestor de inicio. | La CLI de `2531214` respondió «Sumi será la pantalla de inicio la PRÓXIMA vez» ante una confirmación del helper, sin consultar el gestor. E2 consulta la unidad `sddm.service` y el alias `display-manager.service` de systemd. El mensaje identifica el gestor seleccionado, SDDM detenido o el estado sin verificar. El helper sigue limitando el cambio a la configuración de SDDM. |
| Baja | Los clientes trataban `inSync: null` como ajustes pendientes de aplicar. Un error de consulta se presentaba como paquete ausente. | Se reprodujeron ambos mensajes en el singleton de Shell de `db4399b`. Se conserva el estado desconocido y se muestra `configError` si existe. Cuando el helper indica `appliedError`, la CLI devuelve `inSync: null`, incluso si los dos mapas de hashes aparentan estar vacíos. |
| Baja | Un `denied` antiguo o ambiguo se presentaba como cancelación. | La Shell de base mostró «Authentication cancelled» para un JSON antiguo sin `reason`. Los clientes distinguen `cancelled`, `noAgent` y la autorización sin completar. El `127` de polkit se interpreta con el diagnóstico de pkexec en locale C. Una salida sin confirmación fiable se informa con `outcome: unknown`. |
| Media | Una CLI colgada podía bloquear indefinidamente la cola de la Shell o dejar una operación privilegiada ocupada en ambos clientes. | Los casos con demora confirman que la cola y sus acciones salen del estado ocupado. El editor y la Shell dejan agotar primero los plazos de la CLI para pkexec y el helper. Si el proceso del cliente vence, se informa resultado desconocido y se pide estado otra vez. |
| Baja | Una CLI existente que terminaba con `127` se clasificaba como ausente. | Reproducido en el singleton de base con un ejecutable que sale con `127`. Sumi Settings comprueba el ejecutable y el resultado de `QProcess`. La Shell exige el diagnóstico de búsqueda de `env` para informar ausencia. Una respuesta de éxito con salida distinta de cero se descarta salvo el caso documentado de `system log`. |
| Informativa | Bancos y guiones de Login screen apuntaban al árbol retirado de dotfiles. | Los puntos de entrada de la integración ahora resuelven la fuente versionada en `~/Projects/Sumi-Shell/sumi`. El banco actual de E2 usa HOME, XDG y buses aislados y casos con ausencia real de la CLI del PATH. |

## Contrato y compatibilidad

El [contrato JSON](../CLI-JSON.md) conserva `active` como selección del tema en SDDM, `installed` como
instalación del tema Sumi y `inSync` como comparación de los ajustes guardados con los que están en disco.
`displayManager` distingue binario presente, habilitación del servicio, ejecución con PID principal y
unidad seleccionada. Las consultas llaman a systemd en modo de lectura. `themeSelectionKnown` señala si se
pudieron leer los archivos que deciden el tema. [Propiedades de las unidades](https://www.freedesktop.org/software/systemd/man/latest/systemctl.html#show%20PATTERN%E2%80%A6%7CJOB%E2%80%A6),
[alias del gestor](https://www.freedesktop.org/software/systemd/man/latest/systemd.special.html#display-manager.service).

`greeterPending` compara el tema y el tiempo de arranque de los greeters Qt 6 vivos, descendientes del
daemon SDDM, con los archivos del tema. Una instalación, selección o aplicación en disco por sí sola no se
presenta como evidencia de lo que se ve. Cada estado sin comprobar se conserva como `null` o como campo
ausente en respuestas antiguas.

| Combinación | Resultado |
| --- | --- |
| CLI E2 y helper estable `0.6.5-1` | Probado con el paquete real en la VM. Conserva API 1 y añade los datos del gestor aunque el helper antiguo no informe `themeSelectionKnown`. |
| CLI E2 y helper D.1 | Probado contra el helper instalado en la VM. |
| Clientes E2 y CLI antigua API 1 | Fixtures sin los campos de E2 ni `reason`. Los avisos se basan en la información que devuelve esa CLI. |
| Clientes E2 y CLI E2 | API 1 con `displayManager`, `themeSelectionKnown`, `greeterPending`, `configError` y estados de transacción. |
| CLI ausente, API distinta o ejecución fallida | Los clientes distinguen falta de ejecutable, incompatibilidad y fallo al ejecutarlo. El banco de la Shell abrió Login screen sin la CLI. |
| `unknown`, `incomplete`, `reverted`, `recovered` | Los clientes distinguen falta de confirmación, operación que requiere recuperación, restauración del estado previo y recuperación de una operación anterior. Vuelven a consultar el estado. |

## VM `archlinux`

Se verificaron el respaldo de E1, los SHA-256 de los datos administrativos y los paquetes instalados antes de
probar. Se extrajo el paquete experimental en un espacio de montajes privado con copias de la configuración,
el tema y el estado. El daemon real quedó disponible para las consultas de sólo lectura. El helper ejecutó
`apply` y `activate` con privilegios en el entorno privado, incluida la prueba previa como `sddm`.

| Caso | Evidencia |
| --- | --- |
| SDDM real activo con Sumi seleccionado | `selected=sddm.service`, binario instalado, habilitado y en ejecución. Ajustes en disco en sincronía. Con el greeter vivo se comprobó `greeterPending=false` y después `true` al tocar la copia del tema. |
| SDDM real activo con otro tema | `Current=breeze` en la copia privada dio `active=false`. SDDM seguía ejecutándose y `greeterPending=null`. |
| SDDM instalado e inactivo | Fixture de las propiedades de systemd en la VM con SDDM instalado y habilitado, `sddmRunning=false`. |
| Plasma Login Manager, GDM y ausencia de gestor | Fixtures en la VM con `plasmalogin.service`, `gdm.service` y unidad ausente. Una respuesta vacía produjo selección y ejecución desconocidas. No se arrancaron esos gestores. |
| Aplicación y activación con otro gestor | `apply` copió los ajustes y pasó su prueba previa. `activate` escribió `Current=sumi` en el entorno privado, devolvió éxito y avisó que la selección de gestor del fixture era Plasma Login Manager. El enlace del gestor no cambió. |
| Configuración inválida o ilegible | `configError.code=invalid` y `io` para ajustes de usuario, ambos con `inSync=null`. La configuración de SDDM ilegible dio `themeSelectionKnown=false`. |
| Instalación de Sumi ausente | Un montaje hijo ocultó el helper. La CLI devolvió `missing` y conservó los datos de SDDM instalado y en ejecución. |
| Polkit | La denegación real de SSH devolvió `notAuthorized`. Se verificaron la cancelación inequívoca `126`, ausencia de agente, ambigüedad y fallo de ejecución con fixtures. La cancelación interactiva del agente gráfico queda sin repetir. [Contrato de salida de pkexec](https://www.freedesktop.org/software/polkit/docs/latest/pkexec.1.html#RETURN%20VALUE). |

Al salir coincidieron el enlace `display-manager.service`, el `InvocationID` de SDDM y los hashes de los datos
administrativos. `pacman -Qkk` volvió a dar cero archivos alterados en los dos paquetes D.1 de la VM.

## Pruebas y separación de repositorios

| Validación | Resultado |
| --- | --- |
| Focalizadas de Sumi-SDDM | 4 de detección del gestor y greeter, 5 de contrato de errores del helper y 45 del backend del editor. |
| `makepkg --check` | 86 del helper aprobadas y una omitida por requerir historial Git en la copia de construcción. 23 de empaquetado y 45 del backend. |
| Suite general de Sumi-SDDM | 289 Python, 78 del tema y 11 de QtVirtualKeyboard por renderizador. Se usaron software y OpenGL con llvmpipe en Xvfb privado. También pasaron el esquema, lint de 26 QML y `git diff --check`. Persisten los avisos de recursos conocidos de las pruebas Python. |
| Shell, banco de servicio E2 | 19 casos en la copia candidata de `db4399b` y 19 en la copia de referencia. Cuatro casos ejecutados contra la base reprodujeron los defectos de estado y mensajes. |
| Shell, banco de ventanas | 3 comprobaciones en `missing`, 18 en `settings` y 48 en `real`, con cero avisos QML y sin cambios en el `settings.json` de cada banco. |

- **Sumi-SDDM** contiene la detección de systemd y del greeter, las correcciones del contrato, Sumi Settings,
  el singleton de referencia y sus pruebas. El tema QML y el número de versión se conservan.
- **Quickshell** (`6539653`) queda con seis archivos de `tools/login-ui/` modificados en el árbol de trabajo.
  Se corrigieron las rutas, el fixture de CLI ausente y las aserciones de los nuevos textos. El enlace
  `sumi` de ese repositorio apunta a la sesión y queda fuera del diff.
- **Sumi-Shell** (`db4399b)) tiene una propuesta probada en una copia aislada. El diff
  `build/phase-e2/sumi-shell-e2.patch` pasa `git apply --check` sobre su fuente versionada. Abarca el singleton,
  la ventana Login screen, su panel de sistema y una etiqueta de la página de Settings. No se aplicó al
  repositorio fuente ni a la sesión. Commit propuesto `fix: distinguish SDDM integration states and failures`.

Los paquetes experimentales `0.6.5-3` y las evidencias quedan en `build/phase-e2/`, fuera de Git.
`SHA256SUMS` se verificó en el anfitrión y al transferir a la VM. `quickshell-banks.patch` recoge los cambios
de los bancos por separado.

## Riesgos residuales

- La selección que devuelve systemd es la que conoce el gestor de unidades. Una edición manual pendiente de
  recarga puede producir diferencias temporales. En entornos sin acceso al bus, la consulta queda como desconocida.
- La hora de modificación del tema es una señal conservadora. Una reinstalación o un cambio de metadatos puede
  hacer que el greeter aparezca pendiente aunque sus ajustes sean idénticos. La consulta tampoco certifica el
  renderizado ni detecta procesos que el usuario no puede observar. El historial del greeter se consulta con
  `system log`.
- Se ejercieron las propiedades de gestores alternativos con fixtures para conservar la VM en su estado de D.1.
  La validación fuera del banco de la Shell y la aceptación del parche quedan para la revisión del usuario.
