# Sumi-SDDM · G1 · Regresión final y auditoría de seguridad

30 de noviembre de 2026 · Estable `83c2467` · F2 aprobado en `6ea17e5` · API 1 · `VERSION=0.6.5`

## Resumen ejecutivo

La comparación acumulada y las pruebas de G1 localizaron tres regresiones del endurecimiento y dos defectos
preexistentes. Se corrigieron con cambios focalizados en el helper, la espera de `pkexec` y el resumen del journal.
El fallo con mayor impacto podía dejar un cursor administrativo inválido si fallaba la sincronización del
directorio después de publicar `state.json`. La API pública conserva los comandos, los argumentos y el esquema
de 0.6.5. Se mantienen los cambios de semántica documentados durante el endurecimiento.

Los paquetes experimentales `0.6.5-6` se construyeron en la raíz Arch aislada de la VM libvirt `archlinux`.
La prueba del greeter y PAM usó el arranque CachyOS de esa misma VM. La suite final pasó **325 pruebas Python,
78 QML del tema y 11 del teclado virtual por renderizador**, en software y OpenGL. El arranque independiente
de Arch y las validaciones gráficas y de hardware ya pendientes conservan sus límites de evidencia.

## G1.1 · Comparación acumulada

`git diff --stat 83c2467 6ea17e5` da 74 archivos, 10.579 inserciones y 526 eliminaciones en ocho commits.
La comparación usa el árbol de F2 antes de las correcciones de G1. `VERSION`, el esquema JSON, sus artefactos
previos y la política polkit conservan sus bytes respecto a la versión estable.

| Subsistema y archivos | Cambios y puntos cotejados |
| --- | --- |
| Helper y política, `system/` | `sumi-sddm-helper` concentra diario, restauración, historial de bloques, migración, diagnóstico y selección de tema. Secciones por verbo conservan una sola escritura transaccional y un cerrojo. El XML de polkit sigue apuntando al ejecutable exacto y exige autorización de administrador en la sesión local activa. |
| CLI, `tools/sumi-sddm` | Manejo de errores y timeouts, paquetes de stdin, diagnóstico de SDDM, fondos con nombre alternativo, avatar con temporal por operación y metadatos de completado en el parser. Se comparó el árbol de argparse completo. |
| Bibliotecas, `tools/sumiconf/` | `display.py` consulta systemd y los greeters vivos. `sddm_config.py` comparte la lectura de `Current` y `ThemeDir` con el helper y el scriptlet. `probe.py` comparte el juicio del greeter con `greeterlog.py`. `schema.py`, `ini.py`, `state.py`, `paths.py`, `image.py`, `avatar.py` e `install.py` conservan rutas de validación y compatibilidad. |
| Generación y completions | `gen.py`, `completions.py` y las plantillas de Bash, Fish y Zsh generan los tres archivos de `packaging/completions/`. Las diferencias de contexto por shell son deliberadas. `gen --check` verificó los seis destinos generados, incluidos los del esquema. |
| Greeter y arnés | `Avatar.qml`, `Greeter.qml`, `InputField.qml`, `UserStrip.qml`, `Icon.qml`, `VirtualKeyboard.qml`, `MockInputPanel.qml` y `Render.qml` cubren avatares confiables, estado de PAM, foco, tamaño de ventana y teclado opcional. El arnés privado se usa también para vistas previas distribuidas. |
| Editor e integración | `backend.py` y `SystemPanel.qml` ajustan diagnósticos, estado desconocido y espera. `integration/sumi-shell` actualiza la referencia de `SddmTheme.qml`, tres guiones y el banco E2. El servicio que ejecuta Sumi Shell vive en su propio repositorio. Los guiones históricos de entrega quedan identificados en el README de integración. |
| Empaquetado | `PKGBUILD` y `sumi-sddm.install` instalan completions sólo en el tema, amplían `check()` y mejoran los avisos. Las dependencias obligatorias siguen siendo las de estable. `accountsservice` y `qt6-virtualkeyboard` se declaran opcionales. PySide6 sigue siendo de construcción y de ejecución del editor. Los tres shells siguen siendo opcionales. |
| Pruebas y documentación | `tests/py`, `tests/qml`, `tests/qml-vk` y sus fixtures cubren las rutas modificadas. `README.md`, `CLI-JSON.md`, `RECUPERACION.md`, `FASE5-INSTALACION.md` y las auditorías describen instalación, recuperación y límites. |

La revisión de duplicación cotejó el lector de SDDM, el juicio del greeter, la validación de configuración y
la generación. La CLI y el helper validan en ambos lados de un límite de confianza. El editor y Sumi Shell
traducen el mismo contrato en procesos y lenguajes distintos. Se conservó el tratamiento de estados antiguos
y las rutas históricas de la integración. El análisis de imports por AST señaló `os` sin uso en el nuevo banco
`bench/e2.py` y referencias preexistentes en el helper y dos pruebas (`strict`, `shutil`, `QQuickItem`).
Son observaciones de mantenimiento sin impacto de ejecución.

El inventario Git y las búsquedas por cabeceras de claves privadas, claves SSH, tokens conocidos, rutas
absolutas de hogar y archivos grandes se hicieron sobre estable y F2. No aparecieron credenciales ni material
de claves. Las referencias a la subred libvirt y al nombre de la clave de pruebas están en informes
históricos. Los hogares de las pruebas son fixtures. El binario grande detectado es la fuente Inter
distribuida con su licencia. Git excluye `build/` y `tests/out/`. Los paquetes, configuraciones y registros de
G1 quedaron en directorios de pruebas.

## G1.2 · Interacciones y límites de confianza

| Trayecto | Controles y alcance de lo comprobado |
| --- | --- |
| Sumi Settings y Shell → CLI | Los clientes invocan un programa con argv, aplican `--expect` a escrituras concurrentes y distinguen errores, estados desconocidos y operaciones ocupadas. La autorización y la lectura del estado son consultas distintas. Se probó la ventana empaquetada con la CLI real y el singleton actual de Sumi Shell en el banco E2. |
| CLI → polkit → helper | Acción de alcance fijo, entorno restringido por `pkexec`, intérprete `-IB` y código verificado bajo `/usr/lib/sumi-sddm`. El helper admite verbos fijos y un nombre de tema validado. El formato 1 de stdin acota cabecera, INI e imagen, rechaza campos ajenos y revalida contenido. La prueba de autorización denegada usó la política distribuida. [Manual de pkexec](https://polkit.pages.freedesktop.org/polkit/pkexec.1.html) |
| Helper → disco y administración de SDDM | El estado privado usa directorios de root, bloqueo, temporales vecinos y publicación atómica. Se verifican las restauraciones y se conservan los bloques necesarios mientras hay un diario. G1 comprobó la ventana entre `rename` y `fsync`, y ajustó el alcance del barrido en directorios compartidos. `ThemeDir` y los archivos de configuración se tratan como administrados por root. |
| CLI → ajustes y fondos → greeter | La CLI abre la fuente como archivo regular con `O_NOFOLLOW` en la última ruta y usa bloqueo para los archivos propios. El helper recibe bytes y reduce el nombre del fondo instalado a `backgrounds/user.<ext>`. La validación estricta rechaza traversal textual. Las rutas absolutas bajo `/usr/share` dependen de la administración del árbol y sus enlaces. La decodificación se prueba con el greeter como `sddm` y con `no_new_privs` en la prueba previa. |
| CLI → AccountsService → greeter | D-Bus limita la operación según la política del servicio. Cada solicitud prepara su propio PNG en un directorio privado y lo mantiene hasta la respuesta. El greeter restringe avatares a los directorios admitidos. G1 confirmó una escritura real con un UID de prueba y lectura por SDDM. E3.1 aporta la prueba byte a byte y de concurrencia que aquí se reutiliza. |
| CLI → journal e historial | Los recuentos dependen de las credenciales del proceso que escribe en el journal. G1 exige `_UID` del usuario `sddm` para el greeter y UID 0 para el daemon. El JSON reduce las sesiones al nombre del archivo y omite los nombres de usuario de la autenticación. El registro administrativo conserva verbo, resultado y UID de autorización en `/var/lib/sumi-sddm` privado. [Campos de confianza de systemd-journald](https://www.freedesktop.org/software/systemd/man/latest/systemd.journal-fields.html#Trusted%20Journal%20Fields) |
| Shell → completions | La resolución usa parser y esquema generados y la enumeración local del shell. F2 aporta la traza de red y ejecución y los fixtures de comillas y prefijos. G1 volvió a cargar las completions instaladas en PTY de los tres shells. La ejecución de la línea queda sujeta a `argparse` y a la validación de la CLI. |

Se revisaron las llamadas externas, las rutas fijas, los archivos de prueba, la recuperación y las
interacciones con procesos. La auditoría no identificó hallazgos Critical o High. La comprobación de
propietario de la ruta de instalación presupone que root administra el árbol de paquetes. Un cambio
administrativo externo simultáneo a una transacción no participa en el cerrojo de Sumi. La lectura pública
del estado observa los archivos y el proceso en momentos próximos, con `null` para observaciones
indeterminadas. Un resultado desconocido exige consultar el estado y el historial antes de reintentar.

## Hallazgos nuevos y correcciones

| ID | Severidad y clasificación inicial | Reproducción, impacto y corrección | Estado |
| --- | --- | --- | --- |
| G1-01 | Medium · Regresión nueva | En F2 se inyectó un error de sincronización del directorio después del `rename` de `state.json`. Los archivos aplicados conservaban el estado anterior, pero el cursor refería una instantánea que el helper había retirado al descartar el diario. Antes de descartar el diario, ahora el helper comprueba y repone el estado anterior. Si también falla esa reposición, informa `incomplete` y conserva la evidencia para recuperar en la siguiente operación. | Resuelto y validado con dos regresiones de E/S. |
| G1-02 | Low · Regresión nueva | Un `probe` podía borrar un archivo regular ajeno de root en `/etc` o en el tema si coincidía con el sufijo del barrido. Se limita el reconocimiento a los nombres que puede producir Sumi en cada directorio compartido y se verifica el árbol del tema antes de recorrerlo. Los temporales legítimos y los señuelos ajenos se probaron juntos. | Resuelto y validado. |
| G1-03 | Medium · Regresión nueva | Vencido el plazo, `Popen.kill()` puede regresar normalmente si acaba de detectar la salida del proceso. La CLI tomaba ese retorno como cancelación confirmada y descartaba la respuesta de una operación completada. Ahora comprueba la terminación por SIGKILL antes de usar `notStarted`, sólo para un llamador sin privilegios. Mantiene la respuesta real si el proceso ya terminó y usa `unknown` si un llamador root lo detiene. | Resuelto con limitaciones de validación. Carrera reproducida con una fixture determinista. Falta el diálogo de polkit prolongado. |
| G1-04 | Low · Defecto anterior | Un `[Theme]` al final de `/etc/sddm.conf` sin LF unía la entrada nueva a la cabecera, de modo que la activación fallaba. La inserción crea un salto antes de `Current` y la desactivación restaura los bytes originales. | Resuelto y validado con el helper. |
| G1-05 | Medium · Defecto anterior | El resumen confiaba en la etiqueta syslog del daemon para recuentos de sesión y autenticación. Un registro de otro UID se aceptaba como evidencia de SDDM. Se exige el UID acreditado y se descartan los registros del greeter si su UID no pudo resolverse. | Resuelto y validado con registros sintéticos y la consulta real de G1. |

Las pruebas focalizadas reprodujeron los casos en `6ea17e5` antes de los cambios. G1 añadió cinco pruebas
y reforzó la prueba existente de barrido. Las correcciones no cambian el esquema de almacenamiento ni
introducen otro verbo.

## G1.3 · Compatibilidad de API 1

| Superficie | Estable → G1 |
| --- | --- |
| Parser público | Coinciden cadenas de opción, posiciones, aridad, tipos, elecciones, valores por defecto y grupos excluyentes. Se normalizó únicamente el directorio raíz de la salida de desarrollo. F1/F2 agregaron descripciones, metadatos y sugerencias externas al parser. Se conserva el procesamiento de `--` y de las abreviaturas que reconoce argparse. |
| Código de salida y canales | 0 para éxito, 1 para error operativo y 2 para uso inválido. Con `--json` se conserva un solo objeto con `api: 1` y `ok`. Argparse devuelve texto por stderr y deja stdout vacío. `system log` puede devolver código 1 con `ok: true` si un greeter Sumi del arranque tuvo incidencias. Las excepciones operativas que antes truncaban JSON ahora devuelven `timeout` o `internal` según el caso. |
| Configuración y fondos | El esquema y los nombres de claves coinciden. El INI de usuario y las rutas XDG se conservan. Las huellas son opacas y detectan modificaciones, incluidas variantes gestionadas de fondos. El cliente debe usar el `background` devuelto. En el paquete de stdin formato 1 el nombre de imagen sigue siendo fijo y el helper estable puede consumirlo. |
| `system status` | Se preservan `installed`, `version`, `activeTheme`, `decidedBy`, `active`, `applied`, `stamp` y las claves históricas cuando son accesibles. `active`, `activeTheme`, `decidedBy` e `inSync` admiten `null` según el diagnóstico. `configError` es un objeto, `appliedError` un texto opcional. Se añaden `displayManager`, `themeDir`, `themeSelectionKnown` y `greeterPending`. `previousTheme`, `lastChange`, el cursor y el diario dependen del permiso de lectura del estado privado. |
| Mutaciones de sistema | Conservan `changed`, `probe`, `backup` y los campos propios de cada verbo. `backup` y `restored` son identificadores opacos con el formato nuevo. `snapshot`, `canRollback`, `recovered`, `warnings`, `pruned`, `reason`, `outcome` y las señales diagnósticas son adicionales y condicionales. El rollback encadenado conserva el sentido de deshacer. Las opciones dependen de la selección en disco y de la política de autorización. |
| Journal | Conserva recuentos, `sessions`, `greeters` y `sumiOk`. `configTime`, `config`, `customChecked` y `avatarWarnings` precisan la comparación histórica. El valor `config: "none"` aparece si la configuración aplicada resulta ilegible y el código carece de un `custom` esperado. G1 conserva las claves y ajusta la procedencia de los registros. |
| Historial en disco | La primera mutación que prepara estado importa los respaldos legados al formato 2, conserva `backups/` y registra entradas importadas u omitidas. `status` sólo lee. `probe` puede recuperar un diario pendiente. El estable desconoce el historial nuevo. Tras alternar versiones, una edición desde estable se registra al volver como estado externo. |

La comparación diferencial automatizada ejecutó 13 invocaciones con HOME/XDG privados. Tras normalizar
rutas y huellas, el caso `uninstall --user` mantuvo la forma JSON y devolvió la ruta absoluta del perfil
de prueba en `kept`. También se compararon las salidas reales de ambas versiones instaladas durante
la migración. El singleton actualizado de Sumi Shell aprobó los 19 casos de E2 con fixtures API 1,
incluidas respuestas antiguas, estados indeterminados y timeouts. Las tres áreas que consumen JSON
aceptan campos adicionales.

Quedan precisiones de documentación para una revisión posterior. `CLI-JSON.md` omite el valor diagnóstico
`config: "none"`, y la traza de un `internal` del helper está en stderr del helper directo. La CLI captura
ese canal y devuelve el diagnóstico JSON cuando hay respuesta. Las salidas 1 de `system log` son
diagnósticos globales del arranque, aunque cada greeter puede examinarse por separado. La revisión
no detectó una incompatibilidad de formas o argumentos públicos que exigiera incrementar API 1.

## G1.4 · Validación integrada

La raíz Arch copiada de F2 usó los paquetes oficiales ya disponibles, un namespace de red propio y montajes
privados para construir y probar. La prueba con init y PAM usó CachyOS dentro de la VM `archlinux`,
con SDDM `0.21.0-8`, el greeter en Wayland y una sesión Openbox X11. El entorno de construcción Arch
usó SDDM `0.21.0-7`, Qt `6.12.1-1`, Bash `5.3.20`, Fish `4.9.3` y Zsh `5.9.2`.

| Paso | Evidencia |
| --- | --- |
| 1. Instalar y actualizar | Se instalaron los dos paquetes estables `0.6.5-1` y se sembraron historial, config y fondo con su CLI/helper. La actualización a `0.6.5-6` conservó las huellas de los datos antes de la primera mutación. Arch aislado y CachyOS pasaron el cambio de paquetes. |
| 2. Consultar estado | API 1 en ambos. Tras actualizar, `active: false`, `inSync: true` y `displayManager.sddmRunning: true` en la VM. |
| 3 y 4. Escribir desde CLI y leer desde Settings | `config set notchRadius=37` con XDG de prueba. La ventana del editor instalado cargó su QML y el backend leyó 37 por la CLI instalada. |
| 5. Cambiar fondo | Se reemplazó un PNG por otro PNG con nombre de origen que contenía espacios. La variante local se normalizó al nombre instalado. |
| 6. Aplicar como operación privilegiada | La política original negó un `probe` por SSH. Después se autorizó temporalmente sólo la acción del helper para la cuenta de pruebas en esa VM. La CLI invocó `pkexec` real, el helper validó como `sddm`, importó el historial de 0.6.5 y conservó `backups/`. Coincidieron los mapas de hashes de `apply` y `status`, y los bytes de la imagen instalada. |
| 7. Activar | El helper seleccionó Sumi con `active: true`. El arnés reinició SDDM deliberadamente en la VM para abrir un greeter nuevo. La traza de ese proceso informó `ready`, `custom=2` y `QT_QPA_PLATFORM=wayland`. |
| 8. Iniciar sesión real | Se usó una cuenta temporal con contraseña aleatoria y teclado de la VM. Logind confirmó `Service=sddm`, `Type=x11`, `State=active` y `Remote=no`. La misma cuenta había guardado un avatar mediante AccountsService real y la CLI verificó `readableBySddm: true`. |
| 9. Consultar registros | `system log --json` como usuario de la prueba mostró el greeter nuevo con `ok: true`, `config: same`, `customChecked: true`, cero avisos de avatar y sesiones `openbox.desktop`, sin el nombre de la cuenta. La CLI salió con código **1** porque un greeter histórico del mismo arranque había caído al tema integrado al faltar `Main.qml` durante una retirada previa. |
| 10 y 11. Modificar, deshacer y verificar | Se cambió el radio a 43, se aplicó un tercer PNG y se hizo `rollback`. `restored` coincidió con el id anterior y los hashes, permisos y dueños de la configuración y la imagen coincidieron con los de su aplicación. `inSync: false` reflejó correctamente que los cambios preparados por el usuario seguían en XDG. |
| 12. Completar con los shells instalados | Cinco pruebas PTY de Bash, Fish y Zsh pasaron tanto en la raíz Arch como en la VM de la secuencia principal. Los destinos correspondían al paquete principal. |
| 13. Desactivar | `system deactivate` dejó al tema integrado seleccionado otra vez. `cmp` confirmó el `sddm.conf` de partida byte por byte. El historial administrativo registró aplicar, activar, deshacer y desactivar. |
| 14. Integridad y restauración de la VM | `pacman -Qkk` comprobó 89 archivos del tema, 46 del editor, 252 de SDDM y 251 de polkit, con cero alterados. El historial tenía directorio `root:root 0700`, estado y registro `0600`, y ningún diario pendiente. Después se repusieron los paquetes y datos de D.1 (`0.6.5-0.5`), se retiró la regla temporal y la cuenta probada, y se verificaron estado, archivos y paquetes de nuevo. SDDM quedó activo. |

Coincidieron las huellas de los drop-ins, el alias `display-manager.service`, la configuración PAM, las
reglas de polkit, los ficheros de cuentas y la configuración real del usuario de la VM, incluidos los
perfiles de shell. Quedaron registros de la prueba en el journal y en el historial de transacciones
de pacman de la VM. El anfitrión se usó para Xvfb privado, análisis de código e input de la VM.

El primer recorrido llegó a PAM, al journal y a la restauración del fondo. La propia copia del banco PTY
carecía de su módulo auxiliar y el flujo terminó antes de la desactivación. El arnés repuso la VM.
Se corrigió la copia del banco y la segunda ejecución completó la secuencia con los mismos paquetes.
Los registros quedaron en `build/phase-g1/vm-integrated.log` y `vm-integrated-final.log`. La raíz Arch
está registrada en `arch-build.log`.

| Artefacto en `build/phase-g1/out/` | SHA-256 coincidente en la VM y en el anfitrión |
| --- | --- |
| `sumi-sddm-0.6.5-6-any.pkg.tar.zst` | `70b13f8ddc23a10359369f0fc47553c479c6f8d325ba5787b20918ee01e12012` |
| `sumi-sddm-editor-0.6.5-6-any.pkg.tar.zst` | `00e8bf64e745152365fca13f7b6326c5b3a6b286167e91bdc4e4b393f9fae7ef` |

## G1.5 · Matriz de trazabilidad

La columna de evidencia remite a los informes de cada fase. La validación de G1 vuelve a ejercer la
integración entre componentes y las rutas que cambiaron durante esta revisión. La evidencia de pruebas
gráficas, fallos físicos y matrices previas conserva su alcance original.

| Origen e ID | Hallazgo o condición | Clasificación al cierre de G1 y evidencia |
| --- | --- | --- |
| [Auditoría original](STABILITY-SECURITY-AUDIT-2026-11-29.md) · M1 | Fallo aparente tras aplicar | **Resuelto y validado.** Diario, pruebas de rollback de E/S y cortes reales B1.2. G1-01 cubre el error al publicar el cursor que no simulaban esos cortes. |
| Original · M2 | Rollback alternaba dos estados | **Resuelto y validado.** Cadena de padres y límite probados en B1.2, y hashes e id de restauración en G1. |
| Original · M3 | Un avatar ajeno ilegible bloqueaba el helper | **Resuelto y validado.** D1-1 y D1-2. La prueba previa distingue avisos de avatar de errores del tema. G1 usa AccountsService, probe y greeter real. |
| Original · L1, L2, L3 | Errores sin JSON, estado con INI inválido, cancelación y falta de agente | **Resuelto y validado.** B1, B1.3 y E2 conservan códigos y mejoran diagnóstico y salida de clientes. G1-03 cubre la carrera de terminación. |
| Original · L4, L5 | Reloj local ordenaba respaldos y se podaba el original | **Resuelto y validado.** Secuencia, UTC informativo, copia original protegida, poda e importación con [B1](STABILITY-SECURITY-BLOCK1-2026-11-29.md), [B1.1](STABILITY-SECURITY-BLOCK1.1-2026-11-29.md) y E3. |
| Original · L6 | Confusión entre SDDM configurado y gestor activo | **Resuelto y validado.** E2/E3 separan selección, servicio y greeter. El estado G1 constató el servicio en ejecución en la VM. |
| Original · L7 y L8 | Reenvío de login pendiente y pantalla única sin principal | **Resuelto con limitaciones de validación.** Pruebas QML y PAM real para el flujo nominal. Se preservan PAM lento y hardware como pendientes. |
| Original · L9 | Fondo de usuario inconsistente ante fallo y nombre con guion | **Resuelto y validado.** E3 y G1 verifican copias gestionadas y aplicación. La sintaxis documentada admite `--` para nombres que empiezan por guion. |
| Original · L10 | Carrera al guardar avatar | **Resuelto y validado.** [E3.1](STABILITY-SECURITY-PHASE-E3.1-2026-11-30.md) prueba concurrencia, bytes y limpieza. G1 confirma el camino instalado. |
| Original · L11 | Avisos de retirada y opcionales incompletos | **Resuelto y validado.** E1/E3 y paquetes G1. Permanecen los avisos de análisis estático registrados en la suite. |
| Original · L12 | Ausencia de migrador general del esquema de usuario | **Riesgo residual aceptado para esta base.** El esquema de ajustes conserva los bytes de 0.6.5. La migración administrativa es del formato de historial. |
| Original · L13 | Rutas antiguas de integración | **Resuelto y validado.** E2/E3 actualizaron referencias y bancos. G1 ejercitó el servicio del repositorio consumidor actual. |
| Original · I1, I7 | Ausencia de completions y cabecera que aceptaba booleano | **Resuelto y validado.** F1/F2 y pruebas instaladas G1, B1 y pruebas del formato 1. |
| Original · I2, I3 | Gancho de busctl en copia instalada y aserciones internas | **Riesgo residual aceptado en el alcance auditado.** El gancho actúa con el mismo UID. La aserción de la CLI es de una previsualización del usuario con lanzador sin `-O`. El otro caso es del guion histórico de entrega. |
| Original · I4, I8 | Decodificación diferida y caché Python confiada | **Riesgo residual aceptado.** Se verificaron las capas de validación, el UID de prueba y la propiedad de la instalación. No se distribuye bytecode. |
| Original · I5, I6 | Representación de texto y selección de editor | **Pendiente.** Son comportamientos de terminal sin impacto en la API JSON. |
| Original · I9, I10, I11, I12 | Layout del teclado, cierre del editor, URL de archivos y aviso de lint | **Pendiente** para indicador de layout y URL con caracteres especiales. **Riesgo residual aceptado** para espera acotada al cerrar y aviso de `ChoiceBox.qml` reproducido en estable y G1. D.1 resolvió el teclado en pantalla. |
| [B1](STABILITY-SECURITY-BLOCK1-2026-11-29.md) · L1.1–L1.5 | Enteros extremos, manifiestos, plazos, UID de SDDM y utilidad Qt ausente | **Resuelto y validado.** Regresiones del helper y de contrato, códigos y salida JSON. |
| [B1.1](STABILITY-SECURITY-BLOCK1.1-2026-11-29.md) · C1 | Fin de plazo y respuesta a través de tubería cerrada | **Resuelto con limitaciones de validación.** Unidades, pkexec setuid de B1.2 y G1-03. Falta el timeout gráfico prolongado. |
| B1.1 · C2, C3 | Durabilidad de borrados y alta del directorio de estado | **Resuelto y validado.** Orden de fsync en unidades y cortes B1.2. |
| B1.1 · C4, C5 | Duplicados de migración y línea base al reintentar | **Resuelto y validado.** Fixtures de reintento y migración real de G1. |
| B1.1 · C6, C7, C8, C9 | Validar antes de restaurar, diario inválido, poda y temporales abandonados | **Resuelto y validado.** Regresiones de recuperación y prueba reforzada de alcance G1-02. |
| B1.1 · Capacidad y estado | Historial de tamaño no limitado, bloques huérfanos, diario privado | **Resuelto y validado** para poda por límites y deduplicación. **Riesgo residual aceptado** para datos protegidos, errores de almacenamiento y visibilidad del diario, con procedimientos en recuperación. |
| [B1.2](STABILITY-SECURITY-BLOCK1.2-2026-11-29.md) y [B1.3](STABILITY-SECURITY-BLOCK1.3-2026-11-29.md) · H1 | Cancelar en KDE se presentaba como autenticación fallida | **Resuelto y validado.** B1.3 verificó la cancelación gráfica. E2/G1 verifican consumidores y denegación. |
| B1.2/B1.3 · H2, H3, H4 | Migración atribuida a probe, comparación histórica del greeter, conf inexistente | **Resuelto y validado.** Guía de migración, timestamps y distinción entre ausencia y vacío. G1 comprobó la restauración byte a byte y la diferencia entre el greeter actual y el histórico. |
| B1.2/B1.3 · H5 | Regresar a estable y volver a migrar | **Riesgo residual aceptado y documentado.** Los cambios hechos con estable quedan fuera de la importación anterior. El helper nuevo puede reconocer el estado aplicado externo. |
| B1.2/B1.3 · H6 | Faltaba fsync del directorio del fondo | **Resuelto y validado.** E3 y pruebas con fallo de publicación. La durabilidad física sigue dependiendo del almacenamiento. |
| [D](STABILITY-SECURITY-PHASE-D-2026-11-29.md) · D1-1 a D1-3 | Avatares ilegibles, FIFO en el home y pérdida tras cambio de resolución | **Resuelto y validado** en Sumi con fallback y carga desde directorios admitidos. **Problema upstream** para FIFO en AccountsService, identificado aparte. |
| D y [D.1](STABILITY-SECURITY-PHASE-D.1-2026-11-30.md) · D2-1 | Teclado Qt cubría el formulario X11 | **Resuelto y validado.** Teclado bajo control del tema y matriz real D.1 con dos pantallas, input virtual y fallback. |
| D · D3-1, D3-2, D3-3 | Timeout de PAM, mensaje de faillock y respuesta tardía | **Resuelto con limitaciones de validación** para el PAM tardío. **Resuelto y validado** para faillock real y las transiciones tardías del mock. |
| D · D4-1, D4-2, D4-3 | Pantalla sin principal, ancho extremo y reloj fuera de pantalla | **Resuelto con limitaciones de validación** para ausencia de principal real. **Resuelto y validado** para límites geométricos, guardas QML y barrido virtual. |
| D · D5-1, D5-2 | Advertencias PySide6 y uso de memoria | **Problema upstream** para 35 objetos no recolectables. **Resuelto con limitaciones de validación** para la estabilidad del editor en 2.000 ciclos aislados. Pendiente medir una sesión gráfica real. |
| [E1](STABILITY-SECURITY-PHASE-E1-2026-11-30.md) | Avisos, claves de otros grupos, comentarios, extensiones, retirada e instalación | **Resuelto y validado.** Ciclo previo completo y upgrade e integridad G1. Se conserva el aviso conservador cuando la selección es indeterminada. |
| [E2](STABILITY-SECURITY-PHASE-E2-2026-11-30.md) | Gestor distinto, `inSync: null`, falta de API/CLI y salida 127 | **Resuelto y validado.** Editor, banco actualizado de Shell, estado real de la VM y fixtures de incompatibilidad. |
| E2 · UI y privilegios | Denegación ambigua, cola bloqueada, espera y estado tras timeout | **Resuelto con limitaciones de validación.** Casos simulados de timeout y desconocido, casos de denegación reales. Queda el timeout gráfico prolongado. |
| [E3](STABILITY-SECURITY-PHASE-E3-2026-11-30.md) | Precedencia de drop-ins por locale y `ThemeDir` personalizado | **Resuelto y validado.** El lector compartido conserva el estado desconocido. Se contrastó con el lector upstream en E3. |
| E3 · Historial y reaplicación | Fecha no finita, `Current=` previo, modificación administrativa y recuperación de fondos | **Resuelto y validado.** Fixtures y ciclo G1 para valor vacío, migración, imagen aplicada y recuperación exacta. |
| E3.1 | Vida útil del PNG preparado, carreras y limpieza | **Resuelto y validado.** Unidades, prueba concurrente y llamada real. **Riesgo residual aceptado** ante terminación no interceptable o respuesta D-Bus incierta. |
| [F1](STABILITY-SECURITY-PHASE-F1-2026-11-30.md) | Deriva del parser, artefactos generados y empaquetado | **Resuelto y validado.** Generación determinista y `gen --check`, completions instaladas e integridad G1. |
| [F2](STABILITY-SECURITY-PHASE-F2-2026-11-30.md) | Escape de nombres, expansión al completar, cursor, exclusiones, guiones y separador | **Resuelto y validado.** Se reutiliza la traza F2 y se verificó la carga instalada en tres shells. Las limitaciones nativas quedan en el backlog. |
| G1-01 a G1-05 | Fallos de interacción documentados arriba | **Regresiones nuevas** G1-01, G1-02 y G1-03. G1-04 y G1-05 son defectos previos. Todos quedaron corregidos, con la limitación gráfica de G1-03. |

### Pendientes conocidos y riesgo para la versión

| Pendiente | Clasificación e impacto |
| --- | --- |
| Escalado fraccional real en Wayland | **Pendiente.** Puede afectar geometría y foco. Se dispone de Qt/QML en ambos renderizadores y servidor Wayland virtual real a escala de VM. Falta una pantalla con escala fraccional del compositor. |
| Desconexión dinámica de monitores | **Pendiente.** Puede cambiar en caliente la vista disponible. D y D.1 cubren multisalida y cambio de resolución, con foco y autenticación. Falta la desconexión física. |
| Ausencia de monitor principal explícito en hardware real | **Resuelto con limitaciones de validación.** Fallback comprobado por QML en el caso de una salida. Falta la prueba en hardware con esta topología. |
| PAM lento real | **Resuelto con limitaciones de validación.** El greeter evita reenvíos y procesa respuestas tardías en fixtures. G1 usó autenticación real de duración nominal. |
| Timeout gráfico prolongado de polkit | **Pendiente.** Podría afectar el texto que ve el usuario y la certeza de reintentar. La carrera de fin de proceso y el resultado desconocido se cubrieron con fixtures y evidencias anteriores de pkexec real. |
| Memoria del editor en sesión gráfica real | **Pendiente.** D descartó crecimiento sostenido en el banco y G1 cargó la ventana instalada offscreen. Falta la medición representativa de una sesión real prolongada. |
| FIFO en AccountsService | **Problema upstream.** Sumi evita cargar el FIFO del home. AccountsService todavía puede quedarse bloqueado ante entradas externas de ese tipo. La gestión del propio avatar podría requerir recuperación del servicio. |
| Limitaciones nativas de Fish y Zsh | **Riesgo residual aceptado.** Fish sólo expone el proceso hasta el cursor para algunas exclusiones. Fish y Zsh pueden limitar opciones tras `--` antes del subcomando. El widget predeterminado de expansión de Zsh es parte de la configuración del shell y puede expandir texto tecleado antes de entregar el control a la completion. El CLI conserva la validación final. |
| Arranque completo de Arch independiente de CachyOS | **Pendiente.** Arch aislado cubre el contenido de paquetes, actualización, validaciones y completions. Wayland/PAM y systemd PID 1 se probaron en CachyOS dentro de la VM. Falta comprobar un arranque Arch propio para ampliar la evidencia de distro. |

Las limitaciones anteriores no se convierten en bloqueadores por ausencia de evidencia. La relevancia
sube si el anuncio de versión afirma validación explícita de esos equipos, sesiones o entornos.
También quedan como riesgos residuales el acceso que requiera el journal en una instalación concreta,
la precedencia ambigua de archivos de SDDM, la degradación de recuperación por fallo persistente de disco
y la visibilidad del diario sólo para root.

## G1.6 · Suite final

| Verificación | Resultado |
| --- | --- |
| Baseline F2 `6ea17e5` | **320 Python, 78 QML del tema y 11 del teclado por renderizador**, reproducidos antes de aplicar los cambios. |
| Python final | **325 aprobadas**, cero fallos y cero omitidas, incluido el caso que usa el historial Git. El log verbose registra avisos y nombres de pruebas. |
| QML software | **78 y 11**, cero fallos u omitidas. |
| QML OpenGL, Mesa llvmpipe | **78 y 11**, cero fallos u omitidas, en Xvfb privado. |
| `gen --check` | Correcto. |
| Lint QML del tema, pruebas y arnés | 26 archivos correctos. |
| Lint QML del editor | `ChoiceBox.qml:74` registra el aviso conocido de `Window` y salida 255 con `--max-warnings 0`. El resto pasó. El mismo archivo, aviso y salida se reproducen en `83c2467`. |
| `makepkg --check` | Ambos paquetes construidos. Helper, 96 aprobadas y una omitida sin el commit de referencia en la copia. Empaquetado, 24. Completions, 15. Fondos, 5. Backend, 45. |
| `namcap` | PKGBUILD y ambos tarballs comprobados, con los diagnósticos listados abajo. |
| `pacman -Qkk` | Estable, candidato y restauración en VM. Cero archivos alterados en todos los paquetes consultados. |
| `git diff --check` | Correcto en la comparación acumulada y en el parche G1. |

### Advertencias y ejecuciones interrumpidas

- Python conserva avisos de subprocesos y descriptores abiertos al simular el caso de timeout desconocido,
  la tubería cerrada de prueba y 35 objetos no recolectables de PySide6. Coinciden con observaciones de
  las fases anteriores y aparecen en `python-verbose.log`.
- El arnés QML conserva los avisos de fixtures de avatar y las advertencias Qt/Hunspell ya registradas en
  D/E1. La primera puesta en marcha de Xvfb no pudo abrir el socket X11 desde el sandbox y terminó antes
  de iniciar la suite. La ejecución autorizada en un Xvfb privado hizo las cuatro corridas QML completas.
- `namcap` conserva errores de `$startdir` para construir desde el checkout y dependencias de construcción
  inferidas por el analizador del PKGBUILD dividido. Conserva el aviso de etiqueta de mantenedor, intérprete
  POSIX y dependencias que el análisis estático no puede atribuir a usos por subprocess y módulos Python
  privados. Las referencias a `display` y `sddm_config` son módulos empaquetados. QtVirtualKeyboard es
  opcional y su ausencia ya fue probada en D.1. Pacman volvió a informar la clave de base local
  `%INSTALLED_DB%` ya observada en E3/F2. Las transacciones y verificaciones finalizaron correctamente.
- Las seis reproducciones focalizadas previas al parche fallaron como se esperaba, incluidas las cuatro
  del helper y las dos de CLI/journal. Se conservaron en `repro.log` y `repro-2.log`. El primer banco
  integrado se interrumpió por la copia incompleta de los módulos PTY y se restauró. La repetición
  completa y la verificación gráfica posterior están registradas en `vm-integrated-final.log`.

## Bloqueadores y recomendación para G2

No quedan bloqueadores de release identificados en G1. La recomendación es aprobar el cierre de G1 y,
una vez autorizado G2, usar las comprobaciones de paquete, CLI y sesión de este informe como base de
la preparación de la versión. Mantener los pendientes físicos y gráficos con su alcance explícito en
la comunicación de compatibilidad. `VERSION` queda en `0.6.5`. La revisión `6` es de los artefactos
experimentales y sólo se aplicó en el árbol de construcción. G1 termina con la VM restaurada y a la
espera de aprobación.
