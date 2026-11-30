# Sumi SDDM · G2 · Candidato 0.7.0

30 de noviembre de 2026 · G1 aprobado en `dbd237a` · Paquetes definitivos `0.7.0-1`

## Versión y alcance

`VERSION`, `pkgver` y `Version` de los metadatos del tema indican `0.7.0`. La receta conserva `pkgrel=1` y el control que coteja el `pkgver` literal con `VERSION`. La CLI instalada expone API JSON 1, versión de esquema 1 y `kind: "system"`. El editor obtiene de la CLI la versión que muestra en la página de sistema. El historial administrativo usa formato 2. `Theme-API=2.0` corresponde a los metadatos de SDDM.

El esquema, el INI y el JavaScript generados del tema, la política polkit y `Tones.qml` de Black Frost se cotejaron con el estable `83c2467`. Las referencias a 0.6.5 en recuperación, fixtures, migración e informes conservan su contexto. La integración con Sumi Shell mantiene el contrato API 1 validado en G1 y el tema y editor siguen siendo independientes de Sumi Shell y Quickshell. [Auditoría G1](STABILITY-SECURITY-PHASE-G1-2026-11-30.md)

## Construcción e integridad

Se exportó el árbol versionado de `dbd237a` y se incorporaron los cambios de `VERSION`, `PKGBUILD`, `metadata.desktop`, `CLI-JSON.md` y `RECUPERACION.md`. SHA-256 del tar de entrada, cotejado al transferir: `28517f78b642ffb35e7955fa7ab774b6b980a8aeeb85c47e43a3db4305e2743c`. La construcción reutilizó una copia de la raíz Arch Linux oficial de G1, en la VM, con montajes privados y namespace de red. El banco usó `makepkg 7.1.0`, `namcap 3.6.0-3`, SDDM `0.21.0-7` y Qt `6.12.1-1`. El mismo banco actualizó ambos paquetes desde `0.6.5-1`, comprobó `pacman -Qkk` y aprobó los cinco casos de completado instalado.

| Paquete `any` | Dependencias obligatorias | Opcionales |
| --- | --- | --- |
| `sumi-sddm 0.7.0-1` | `sddm`, `qt6-declarative`, `python`, `polkit`, `util-linux`, `systemd` | `qt6-imageformats`, `qt6-virtualkeyboard`, `accountsservice`, `sumi-sddm-editor` |
| `sumi-sddm-editor 0.7.0-1` | `sumi-sddm=0.7.0-1`, `python`, `pyside6`, `shiboken6`, `qt6-declarative`, `hicolor-icon-theme` | `qt6-svg` |

Las dependencias de construcción son `python`, `pyside6` y `hicolor-icon-theme`. Se compararon los 59 archivos ordinarios del tema (incluido el scriptlet) y los 32 del editor con sus fuentes. Se verificaron el enlace relativo al tema, los metadatos, los dueños `root:root`, los modos `0755` de directorios y ejecutables y `0644` de los archivos de datos. Los `.BUILDINFO` contienen el SHA-256 `3c5d3fdf9b8b9d00063cf496c23b1978e8f2c25960f56f5f5670bd3d6b2691ac` del `PKGBUILD`.

Los tres archivos generados de completado pertenecen al tema, en `fish/vendor_completions.d`, `bash-completion/completions` y `zsh/site-functions`. También se cotejaron el esquema, `theme.conf`, `schema.js` y `CONFIG.md`. La acción polkit autoriza al administrador de una sesión local activa para la ruta exacta del helper, con `auth_admin` y sin concesión a sesiones inactivas. La lista de contenido y la búsqueda de patrones de credenciales confirmaron que se excluyeron fixtures de pruebas, registros y marcas de compilación experimental. Los componentes `Mock*.qml` del arnés distribuido pertenecen a la vista previa. El paquete conserva los avisos de administración de SDDM en su scriptlet.

| Archivo | SHA-256 |
| --- | --- |
| `sumi-sddm-0.7.0-1-any.pkg.tar.zst` | `a34180d843a3ad7fd7ae0931b34c8def006de82033e27e34c1d740ef917b04fe` |
| `sumi-sddm-editor-0.7.0-1-any.pkg.tar.zst` | `159b18b243750926ed975ce5621dfc5af5dc6166f2a127d962bdf6be6611cffa` |

Los hashes coincidieron en la raíz Arch, en la copia local y antes de instalar en el arranque CachyOS. Los paquetes y las evidencias están bajo `build/phase-g2/`, excluido de Git. [SHA256SUMS](../releases/0.7.0/SHA256SUMS)

## Validación instalada en `archlinux`

La VM arrancó CachyOS con SDDM `0.21.0-8`, `qt6-base 6.12.1-1`, `qt6-declarative 6.12.1-1.1`, PySide6 `6.12.0-4.1`, polkit `128-1.1` y AccountsService `26.27.3-1.1`. Se verificó el greeter inicial, la integridad de los paquetes instalados y una copia recuperable de los datos antes de cambiar el entorno. Ambos paquetes de partida eran `0.6.5-0.5`. El recorrido instaló el estable `0.6.5-1`, generó ajustes, fondo y respaldos con su CLI y helper, y luego actualizó realmente a `0.7.0-1`.

| Comprobación | Evidencia |
| --- | --- |
| Conservación al actualizar | Coincidieron las huellas previas y posteriores de los ajustes de usuario, el fondo, los archivos aplicados, la configuración de SDDM y el historial legado, antes de la primera mutación del candidato. |
| CLI, editor y estado | `version --json` devolvió `0.7.0`, API 1 y esquema 1. El editor instalado mostró `Sumi SDDM 0.7.0 is installed` en QML y leyó `notchRadius=37` después de cambiarlo con la CLI. `system status` vio SDDM en ejecución, Sumi aún sin seleccionar y el estado aplicado en sincronía. |
| Privilegios y migración | La política por defecto denegó el `probe` por SSH en estable. La autorización temporal de la VM cubrió sólo la acción del helper y la cuenta del banco. `pkexec` real ejecutó el helper del candidato. La primera aplicación migró al formato 2, importó respaldos y conservó `backups/` byte a byte. Coincidieron los bytes del fondo y las huellas JSON de `apply` y `status`. |
| Activación, avatar y PAM | Sumi quedó seleccionado. El greeter nuevo arrancó en Wayland y registró `ready` con `custom=2`. La cuenta temporal guardó el avatar con AccountsService real y SDDM lo pudo leer. `loginctl` confirmó una sesión gráfica activa, local, de tipo X11 y servicio `sddm`, con Openbox. |
| Journal | El PID `51344` del candidato registró `ok: true`, `config: "same"`, `customChecked: true` y cero avisos de avatar. El cursor anterior al arranque delimitó una autenticación satisfactoria nueva. El resumen omitió el nombre de la cuenta. `system log` devolvió 1 con `ok: true` por el PID histórico `3877`, que había caído al tema integrado al faltar `Main.qml`. |
| Rollback | Tras aplicar otros ajustes y otro fondo, `rollback` volvió al id de instantánea anterior y repuso los hashes, modos y dueños del estado aplicado. Los cambios preparados por el usuario siguieron en su perfil (`inSync: false`). |
| Completions instaladas | Cinco pruebas PTY aprobadas, con carga de los archivos instalados en Bash, Fish y Zsh y validación contra el parser y el esquema. |
| Desactivación y recuperación | `deactivate` repuso `/etc/sddm.conf` byte a byte y el estado volvió al tema integrado. `probe` pasó. El historial contenía aplicar, activar, deshacer y desactivar, con directorio de root `0700`, registro y estado `0600`, sin diario pendiente. |
| Integridad y restauración | `pacman -Qkk` registró cero alterados de 89 archivos del tema, 46 del editor, 252 de SDDM y 251 de polkit durante la prueba del candidato. Se repusieron ambos paquetes `0.6.5-0.5`, el estado, los fondos y los archivos de SDDM. Coincidieron las huellas de las rutas protegidas, incluidas PAM, cuentas, polkit, drop-ins y perfil del usuario de la VM. Se retiraron la cuenta y autorización temporales, se repitió `pacman -Qkk` y SDDM quedó activo en el greeter. |

La primera transferencia se corrigió para el shell Fish de la VM. El primer recorrido instalado llegó a PAM, journal y rollback, pero la copia del banco PTY carecía de los módulos del checkout. La restauración pasó. Se completó el recorrido con la copia íntegra del banco y los mismos paquetes. Los logs locales `vm-integrated-first.log`, `vm-integrated.log` y `vm-restored.log` conservan ambas ejecuciones y la comprobación posterior. Se retiraron los directorios temporales de G2 de la VM. Quedaron entradas históricas en el journal y el registro de pacman de la VM.

## Cierre en el anfitrión físico

El 30 de noviembre se instalaron los dos paquetes verificados de G2 en una transacción de `0.6.5-1` a `0.7.0-1`. El anfitrión CachyOS usaba SDDM `0.21.0-8`, Qt `6.12.0`, PySide6 y Shiboken6 `6.12.0-3.1` y una GPU Radeon Navi 33. Se conservaron los paquetes congelados y la selección de SDDM. `pacman -Qkk` registró cero alterados en el tema, el editor, SDDM y polkit. La CLI instalada devolvió API JSON 1 y `inSync: true`. El editor instalado abrió fuera de pantalla y leyó los 41 ajustes. Fish pasó la prueba interactiva aislada. Los archivos de completado de Bash y Zsh se cotejaron con los del paquete.

| Comprobación | Evidencia |
| --- | --- |
| Respaldo de recuperación | Se verificaron el SHA-256 del archivo de estado previo y los de ambos paquetes `0.6.5-1` bajo `/var/backups/sumi-sddm/`. Los ajustes de usuario y aplicados, los fondos y los archivos de SDDM coincidieron por SHA-256 con el respaldo. |
| Migración administrativa | `state.json` está en formato 2. El log registra `migrate imported:8 skipped:0` a las 17:31:19 y `apply unchanged` a las 17:31:27, hora local. El cierre comprobó las ocho instantáneas y los SHA-256 de sus ocho bloques referenciados. Coincidieron los 24 archivos de `backups/` con el respaldo previo, junto con el inventario, los propietarios y los modos. El helper devolvió `pendingTransaction: false`. |
| Inicio de sesión real | Tras el reinicio manual del mantenedor, el greeter X11 PID `858` cargó el tema instalado y registró `ready` a las 17:34:01 con `custom=7`. SDDM registró un intento de autenticación fallido y luego uno correcto a las 17:34:20. PAM abrió la sesión local Wayland con Hyprland `0.57.2-2.1`, que logind confirmó activa. `system log --json` devolvió salida 0 y `sumiOk: true`. Para ese PID, `config` fue `same`, `customChecked` fue `true`, `problems` quedó vacío y `avatarWarnings` fue `0`. La evaluación se acotó al arranque y PID de esta prueba. |
| Aviso QML `contentWidth` | Advertencia de la dependencia `qt6-virtualkeyboard 6.12.0-1.1`. Su `Components/PopupList.qml` declara `contentWidth` sobre un `ListView`, que ya la hereda. Se observó tanto en la prueba fuera de pantalla como en el greeter real. Se clasifica como no bloqueante en este anfitrión. El greeter cargó Sumi y completó el inicio de sesión. |

El mantenedor aceptó la validación del greeter en este hardware. El cierre fue documental y reutilizó los paquetes G2 y los resultados de la suite.

## Suite y diagnósticos

| Comprobación | Resultado |
| --- | --- |
| Python | 325 aprobadas, sin fallos ni omisiones. El comando combinado usado para QML también ejecutó su fase Python integrada, con el mismo resultado. |
| QML software | 78 del tema y 11 del teclado virtual, sin fallos ni omisiones. |
| QML OpenGL | 78 del tema y 11 del teclado virtual, sin fallos ni omisiones, con Mesa llvmpipe en Xvfb privado. |
| `gen --check` | Correcto en el checkout y en `makepkg`. |
| Lint QML | 26 archivos del tema, pruebas y arnés correctos. El lint del editor reprodujo la advertencia de `Window` en `ChoiceBox.qml:74` (salida 255) y la salida 255 sin mensaje de `Tones.qml`; ambas constan en los logs de G1 para `83c2467`. El resto pasó. |
| `makepkg --check` | Dos paquetes construidos. Helper 96 aprobadas y una omitida porque el árbol de construcción se exportó sin `.git`. Esa prueba pasó en el checkout. Empaquetado 24, completions 15, fondos 5 y backend 45, todas aprobadas. |
| `namcap` | 49 diagnósticos frente a 50 en G1, tras normalizar el orden de las rutas. Ninguno nuevo. En esta raíz no se repitió la inferencia de `makedepends` adicionales para el paquete dividido. |
| `git diff --check` | Correcto. |

El log Python conserva los avisos conocidos de subproceso y descriptores abiertos en la prueba de timeout, la tubería cerrada simulada y 35 objetos no recolectables de PySide6. Los avisos de Qt, avatares de fixtures y Hunspell del arnés se documentaron en G1. Pacman en la raíz aislada conservó el aviso `%INSTALLED_DB%`, con las transacciones y verificaciones completadas.

`namcap` conserva el diagnóstico por `$startdir` de la receta local, la etiqueta de mantenedor ausente, las referencias al módulo privado `sumiconf`, el intérprete POSIX, el módulo opcional Qt Virtual Keyboard y dependencias que el análisis estático no detecta a través de subprocesos o QML. La receta conserva las dependencias de G1. Los dos paquetes estables también se analizaron como control.

## Compatibilidad y riesgos residuales

La evidencia cubre empaquetado y completions en Arch aislado, y actualización, greeter Wayland, Openbox X11 y PAM nominal en CachyOS dentro de la VM. En el anfitrión CachyOS cubre la actualización, la migración administrativa, el greeter X11 y una sesión Hyprland Wayland con el Qt 6.12.0 congelado. La validación funcional del teclado virtual corresponde a los dos renderizadores del banco QML. La integración con Sumi Shell corresponde a G1. Los resultados forman parte de una revisión interna.

| Riesgo o límite | Alcance |
| --- | --- |
| Pantallas y Wayland | Siguen pendientes el escalado fraccional, la desconexión física y la comprobación en hardware sin monitor principal explícito. El banco anterior cubre cambio de resolución, varias salidas virtuales y el fallback de una salida. |
| Tiempos y sesión gráfica | PAM lento real, un diálogo gráfico de polkit prolongado y la medición de memoria del editor en una sesión gráfica larga siguen pendientes. Los estados tardíos de PAM y el timeout se probaron con fixtures. |
| Distribuciones y hardware | Queda pendiente un arranque completo de Arch independiente de CachyOS. La validación física corresponde al anfitrión descrito arriba. |
| Recuperación y diagnóstico | Un fallo persistente de disco puede impedir completar la recuperación. Los cambios administrativos externos no usan el bloqueo de Sumi. La precedencia ambigua en SDDM, los permisos del journal y el acceso sólo para root al diario pueden limitar el diagnóstico. |
| Dependencias opcionales y shells | AccountsService conserva su posible bloqueo con FIFO ajenas. Fish y Zsh tienen límites de contexto y expansión propios que se documentaron en G1. |
| Volver a 0.6.5-1 | Una vuelta completa requiere restaurar la copia previa de configuración, fondos e historial además de los paquetes. El helper anterior conserva su política de poda y desconoce el formato administrativo 2. |

## Preparación de publicación

La validación de 0.7.0 está cerrada. No se identificaron nuevos bloqueadores de seguridad, autenticación, recuperación o integridad. El changelog, el texto de GitHub Release y la guía de instalación, actualización y recuperación están preparados. El commit de cierre documental sobre `71cc887` es el destino propuesto del tag `v0.7.0`. Su creación y la publicación quedan pendientes de autorización independiente. La propuesta AUR queda condicionada a confirmar su mantenimiento. [Changelog](../../CHANGELOG.md) · [GitHub Release](../releases/0.7.0/GITHUB-RELEASE.md) · [Instalación y recuperación](../releases/0.7.0/INSTALL.md)
