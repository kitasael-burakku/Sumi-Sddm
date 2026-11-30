# Sumi-SDDM — D.1 · Teclado virtual y cierre de estabilidad

30 de noviembre de 2026 · Base `b5a3809` · `VERSION` verificado en `0.6.5`

## Causa y corrección

SDDM 0.21 crea un `QQuickView` y un motor QML por pantalla. Cada formulario instanciaba el teclado virtual, y cada motor registraba su propio `InputContext` en el contexto de plataforma del proceso. En la reproducción con dos motores, el primer campo tenía foco y aceptaba teclas físicas, pero un clic sobre su panel introducía cero caracteres. El mismo clic escribía con una sola vista o en la segunda vista. [Código de SDDM](https://github.com/sddm/sddm/blob/v0.21.0/src/greeter/GreeterApp.cpp#L132-L175), [código del contexto de Qt](https://codebrowser.dev/qt6/qtvirtualkeyboard/src/virtualkeyboard/qvirtualkeyboardinputcontext_p.cpp.html), [contrato de InputPanel](https://doc.qt.io/qt-6.12/qml-qtquick-virtualkeyboard-inputpanel.html).

La vista principal carga un único `InputPanel` opcional antes de enfocar un campo. `InputContext.inputItem` permite mover ese panel al formulario que recibió el foco, incluso si pertenece a otro motor. El panel sólo envía teclas mientras el campo y la ventana corresponden a ese formulario. El botón, la disposición y el estilo de Login Edge conservan el comportamiento de D.1.

Al preparar la prueba con una pantalla, SDDM actualizó el recuento antes de destruir la vista secundaria. En la primera corrección, esa vista transitoria creaba otro panel y el greeter se cerraba. Dos motores aislados reprodujeron el cierre. Fijar la elección de la vista que crea el teclado al iniciarla eliminó esa segunda instancia y la prueba conserva la escritura en la vista que queda.

## Pruebas automatizadas

| Prueba | Resultado |
| --- | --- |
| Python | 268 aprobadas |
| QML, software | 78 aprobadas |
| QML, OpenGL con Mesa llvmpipe | 78 aprobadas |
| QML, teclado real de Qt | 11 aprobadas por renderizador, software y OpenGL |
| Clics sobre el panel real con dos motores QML | Principal → secundaria → principal. La misma instancia acepta teclas virtuales y físicas en cada ventana y escribe sólo en el campo enfocado. |
| Esquema, lint del proyecto y `git diff --check` | Correctos. El lint cubrió 26 archivos. `Main.qml` conserva los avisos de la comprobación directa por propiedades de contexto aportadas por SDDM. |

## Paquetes instalados en la VM

Construidos en `build/test-phase-d1-0.5/`. SHA-256 verificado antes y después de transferir. Comparados con el árbol fuente y con los QML instalados. `pacman -Qkk` registró cero archivos alterados en ambos paquetes.

| Archivo | SHA-256 |
| --- | --- |
| `sumi-sddm-0.6.5-0.5-any.pkg.tar.zst` | `c20e7b17209ffafd9aa732fb44a142eb1febf7c5386d5d00d64f4abacb0013b9` |
| `sumi-sddm-editor-0.6.5-0.5-any.pkg.tar.zst` | `5d039b1f58212777b41290cb0db0eb0ea1e16da6131f417f6517d692fc6c7b05` |

## Pruebas del greeter en `archlinux`

El greeter de Sumi inició en todos los perfiles. SDDM autenticó a la cuenta temporal y abrió la sesión de prueba en cada caso.

| Perfil | Resultado |
| --- | --- |
| X11, una salida | Inicio de sesión con clics en el teclado virtual |
| X11, dos salidas (`all`) | Inicio de sesión virtual por separado en ambas salidas y físico en la secundaria |
| X11, dos salidas (`primary`) | Inicio de sesión virtual en la principal y físico después de pulsar en la secundaria |
| X11, `InputMethod=` vacío | Inicio de sesión físico. El entorno del greeter carecía de `QT_IM_MODULE=qtvirtualkeyboard`. |
| X11, módulo QtVirtualKeyboard ausente para SDDM | Inicio de sesión físico con el import QML y el plugin de entrada ocultos mediante la configuración temporal del servicio. |
| Wayland, una salida | El greeter ejecutó `QT_QPA_PLATFORM=wayland`. El teclado físico autenticó y abrió una sesión Openbox de prueba. |

## Estado final

- VM encendida con el greeter Wayland normal, una salida virtio y los dos paquetes `0.6.5-0.5` definitivos. El XML inactivo coincide con el respaldo de una pantalla posterior a la instantánea. El disco activo conserva la capa `pre-phase-d1`.
- `theme.conf.user` conserva el SHA-256 previo a la prueba. Retirados los ajustes temporales de X11 y QtVirtualKeyboard, la cuenta `sumivk` y su directorio personal. La selección que recordaba a esa cuenta pasó a `sddmeditor` y Plasma. Confirmada la ausencia de reglas activas de polkit para la acción de Sumi.
- SSH operativo con la misma clave de pruebas, guardada con modo `0600` en `~/.ssh/sumi-sddm-archlinux-d1` y con la clave del servidor fijada. El firewall de la VM conserva la entrada TCP/22 desde `192.168.122.0/24` y su política de entrada `drop`.

D2-1 quedó resuelto. En el alcance de D y D.1 quedaron cerrados los hallazgos Medium o superiores. En las suites aparecieron los avisos conocidos de PySide6 y el diccionario opcional `en_GB` de Hunspell, con las pruebas aprobadas.

## Backlog

- Escalado fraccional real en Wayland.
- Desconexión dinámica de monitores.
- Ausencia de monitor principal explícito en hardware real.
- Timeout del diálogo de polkit superior a diez minutos.
- Medición de memoria del editor en una sesión gráfica real.
- PAM lento real.
- Incidencia upstream de AccountsService al leer un avatar FIFO, documentada en el [informe de D](STABILITY-SECURITY-PHASE-D-2026-11-29.md#22-fifo-como-avatar-d1-2).
