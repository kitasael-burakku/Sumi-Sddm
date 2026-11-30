# Sumi-SDDM — E1 · Empaquetado y ciclo de vida

30 de noviembre de 2026 · Base `b8db970` · `VERSION=0.6.5`

**E1 validada.** Las transacciones de pacman conservaron la configuración, los fondos aplicados y el historial
administrativo. La retirada avisa si SDDM tiene Sumi seleccionado. El paquete del tema funciona sin el editor ni
Sumi Shell, y su instalación conserva la selección del gestor de inicio.

## Hallazgos y correcciones

Se revisaron el [informe original, L11](STABILITY-SECURITY-AUDIT-2026-11-29.md#l11--empaquetado-avisos-de-desinstalación-incompletos-y-dependencias-opcionales),
el cierre de [D.1](STABILITY-SECURITY-PHASE-D.1-2026-11-30.md), el PKGBUILD dividido, sus lanzadores, el script de
pacman y los archivos de ambos paquetes. No se encontraron hallazgos de severidad media o superior en E1.

| Severidad | Hallazgo | Evidencia y corrección |
| --- | --- | --- |
| Baja | L11 · El aviso de retirada omitía los drop-ins y podía confundir una clave fuera de `[Theme]` con la selección del tema. | Se retiró D.1 con `Current=sumi` en `/etc/sddm.conf.d/zzzz-sumi-e1.conf`. El helper detectó la selección y pacman omitió el aviso. `pre_remove` reutiliza ahora el lector del helper, en sólo lectura y con un límite de tiempo. Si falla la consulta, avisa que se revise la selección. |
| Baja | La resolución del tema omitía comentarios de fin de línea y archivos de configuración sin sufijo `.conf`. | El helper de D.1 no detectó un drop-in con `[Theme] # ajuste local` y `Current=sumi # seleccionado`. El lector respeta los comentarios, exige la sección `[Theme]` y lee los archivos regulares visibles de ambos directorios en orden de nombre, con `/etc/sddm.conf` al final. Pacman avisó al retirar E1 con un drop-in sin extensión y con comentarios. [Lector de SDDM 0.21.0](https://github.com/sddm/sddm/blob/v0.21.0/src/common/ConfigReader.cpp#L128-L205). |
| Baja | `post_install` decía que Sumi estaba inactivo aunque podía seguir seleccionado tras una retirada. | Al reinstalar D.1 con el mismo drop-in, el mensaje decía «NO activo» y `status` devolvía `activeTheme=sumi`. El mensaje nuevo describe la conservación de la selección. `post_upgrade` sirve tanto para la actualización como para la reinstalación de la misma versión. |
| Baja | L11 · Faltaban dos dependencias opcionales en el paquete. | `.PKGINFO` omitía `accountsservice` para cambiar el avatar y `qt6-virtualkeyboard` para el teclado en pantalla cuando SDDM lo configura. Ambos figuran en `optdepends` y en el README, junto con WebP, el editor y su soporte opcional de icono SVG. |
| Informativa | `post_remove` invitaba a borrar a mano una ruta que también alberga el historial administrativo. | El script identifica los archivos conservados y la guía cubre cómo elegir otro tema antes o después de la retirada. Pacman retiró los archivos del paquete y dejó intactos `theme.conf.user`, `backgrounds/` y `/var/lib/sumi-sddm/`. |

El paquete del tema conserva sus dependencias de ejecución. SDDM y Qt declarative aportan el greeter Qt 6 y sus
módulos, Python ejecuta la CLI y el helper, polkit aporta `pkexec`, util-linux aporta `setpriv` y systemd aporta
`busctl` y `journalctl`. El límite de `pre_remove` usa `timeout` de coreutils, incluido en `base`. El editor
depende de la misma versión y revisión del paquete del tema. PySide6 se usa al construir y probar ambos
subpaquetes y al ejecutar el editor. Las rutas del greeter, polkit e imagen WebP se cotejaron con el contenido de
los paquetes de Arch Linux y el propietario en CachyOS. [SDDM en Arch](https://archlinux.org/packages/extra/x86_64/sddm/files/),
[polkit en Arch](https://archlinux.org/packages/extra/x86_64/polkit/files/),
[WebP en Qt](https://archlinux.org/packages/extra/x86_64/qt6-imageformats/files/),
[paquete base de Arch](https://archlinux.org/packages/core/any/base/).

## Recuperación y validación en `archlinux`

La VM libvirt ejecuta CachyOS con SDDM `0.21.0-8`, Qt `6.12.1` y pacman `7.1.0.r9.g54d9411-6`. Antes del
primer `pacman -R` se verificó la instantánea externa de disco `pre-phase-e1` con el sistema de archivos
congelado por el agente invitado. Su padre es `pre-phase-d1`. En la VM se guardó
`/root/sumi-phase-e1/before.tar` con modo `0600`, propietario `root:root`, ACL y atributos extendidos. Se
verificó su SHA-256 y se comparó contra el disco antes de retirar los paquetes. Los originales de D.1 se
apartaron dentro de la VM al usar un historial de prueba. La copia y los datos administrativos originales
se conservaron.

| Caso | Resultado en la VM |
| --- | --- |
| Instalación limpia del tema `0.6.5-2` | Sin editor, Sumi Shell ni Quickshell. La CLI devolvió `kind=system` y `api=1` como usuario ordinario. `Current=` se mantuvo y no aparecieron configuración aplicada, fondos ni estado del helper. Se conservó también un enlace a `plasmalogin.service` en un espacio de montajes privado. |
| Retirada con otro tema efectivo | Con `Current=`, sin aviso de tema seleccionado ni datos administrativos creados. Se retiró el directorio del tema vacío de datos de usuario. |
| Actualización real `0.6.5-1 → 0.6.5-2` | Los dos paquetes estables se instalaron desde sus artefactos previos. El helper de 0.6.5-1 generó el fondo PNG, la configuración aplicada, la activación y sus respaldos y registro. La actualización conservó archivos, metadatos, ACL y atributos extendidos del estado anterior, incluido el formato de historial previo a la migración. |
| Reinstalación `0.6.5-2 → 0.6.5-2` | Pacman ejecutó `post_upgrade`. La comparación con el archivo de 0.6.5-1 volvió a coincidir. |
| Retirada con Sumi seleccionado por un drop-in | Se emitieron los avisos de selección y conservación. Desaparecieron el tema empaquetado, los lanzadores, el helper y su acción polkit. Coincidieron el contenido y los metadatos de la configuración de SDDM, los fondos, la configuración aplicada y el historial. |
| Fallback después de retirar | El greeter Qt 6, como usuario `sddm` en `--test-mode` offscreen, abrió el directorio residual, registró `Fallback to embedded theme` y creó una vista. Continuó hasta el timeout de la prueba. |
| Instalación posterior a la retirada | Sumi seguía seleccionado por el drop-in. El mensaje respetó esa selección y el helper volvió a detectar la configuración y el fondo aplicados, con los mismos datos administrativos. |

`pacman -Qkk` dio **0 archivos alterados** en todos los casos con los paquetes instalados. E1 registró 77
entradas en el tema y 46 en el editor. Se compararon también los bytes, el destino del enlace relativo y los
modos de los archivos instalados con los tarballs. El helper y sus directorios de código quedaron `0755`;
los módulos, el esquema y la política quedaron `0644`, todos propiedad de `root:root`. `pacman -Qo` confirmó
la propiedad del helper, el esquema y la política. `pkaction` confirmó `exec.path` fijo y `auth_admin` para la
sesión activa local, con `no` para las sesiones inactivas y remotas.

Los paquetes carecen de unidades de servicio, configuración en `/etc`, datos en `/var` y hooks propios de ALPM.
Los hooks observados en la VM son los de systemd, cachés de iconos y escritorio, y el detector de reconstrucción
de paquetes. Durante las transacciones se conservaron el enlace real `display-manager.service` y el
`InvocationID` de SDDM. El respaldo verificado permitió restaurar el estado de D.1 de forma selectiva, sin
revertir toda la VM. Quedaron instalados los dos paquetes `0.6.5-0.5`, con los hashes de los datos originales y
la configuración de usuario verificados y con cero archivos alterados en la comprobación final.

## Pruebas y artefactos

| Prueba | Resultado |
| --- | --- |
| Regresiones de empaquetado y ciclo de vida | 23 pruebas de empaquetado y 5 de estado y uso del helper. Cubren avisos de cada scriptlet, prioridad de configuración, optdepends, exclusión de datos administrativos y permisos. |
| `makepkg --check` | Esquema correcto, 83 pruebas del helper aprobadas, 23 de empaquetado y 40 del backend. Una prueba preexistente quedó omitida en la copia de construcción porque requiere el commit `83c2467` en Git. La suite general del repositorio sí la ejecutó. |
| `namcap` 3.6.0 | Comparado contra el PKGBUILD de `b8db970` y los paquetes de D.1. El error de dependencia no declarada de QtVirtualKeyboard pasó al aviso «detected but optional». El resto de diagnósticos coincidió. |
| Suite general | 277 pruebas Python. Para QML, 78 pruebas del tema y 11 del teclado real por renderizador, software y OpenGL con Mesa llvmpipe en un Xvfb temporal. `gen --check`, lint de los 26 archivos QML y `git diff --check` correctos. |

Los diagnósticos preexistentes de `namcap` incluyen `$startdir` por la construcción local, la etiqueta de
mantenedor ausente, módulos Python privados, el lanzador POSIX y dependencias que el análisis estático no
reconoce. Se conservaron los avisos de recursos de Python de las pruebas de timeout y finalización de PySide6,
las imágenes ausentes usadas como fixtures, el aviso de `PopupList.contentWidth` de Qt y el diccionario
opcional `en_GB` de Hunspell. El primer lanzador QML heredó el tema de escritorio y trató de abrir un display
GTK. Se completó la parte QML con entorno aislado y OpenGL en Xvfb. La prueba offscreen de fallback en la VM
requirió `QT_FORCE_STDERR_LOGGING=1` para capturar los mensajes del greeter por stderr.

Los dos tarballs de `build/test-phase-e1-2/` llevan la marca `[TEST BUILD phase E1]` en su descripción. Sólo
la copia de construcción usó `pkgrel=2`, para que pacman ejecutara una actualización desde `0.6.5-1`.
`pkgrel=1` y `VERSION=0.6.5` permanecen en el repositorio. SHA-256 verificado antes y después de transferir
los tarballs. El directorio de build, incluidos los registros y el arnés de la VM, queda fuera de Git.

| Archivo | SHA-256 |
| --- | --- |
| `sumi-sddm-0.6.5-2-any.pkg.tar.zst` | `73827eca2b6ef4e395577b511848a1264b916bbaf7bd4252fb3fb5257376e96f` |
| `sumi-sddm-editor-0.6.5-2-any.pkg.tar.zst` | `df10006f459cccbf54b40c2b164250caa0486c0f80c4121b1685787616838bd2` |

## Limitaciones y riesgos residuales

- El ciclo de vida se ejecutó en CachyOS. Para Arch Linux se cotejaron las dependencias, sus rutas y el
  contrato de los scripts de pacman. Queda pendiente una ejecución equivalente en una instalación Arch
  sin las capas de CachyOS. [Arch PKGBUILD(5)](https://man.archlinux.org/man/PKGBUILD.5.en#INSTALL/UPGRADE/REMOVE_SCRIPTING).
- El lector aplica un orden léxico. SDDM usa el orden de Qt sensible a la configuración regional. Los nombres
  de drop-in cuyo orden relativo depende de la configuración regional, o un `ThemeDir` personalizado, pueden
  afectar al diagnóstico. El aviso se basa en la configuración en disco, que puede diferir de la cargada por
  un SDDM que lleva tiempo ejecutándose. [Carga de configuración de SDDM](https://github.com/sddm/sddm/blob/v0.21.0/src/common/ConfigReader.cpp#L128-L171).
- Al retirar Sumi, `Current=sumi` permanece bajo control del administrador. El fallback quedó comprobado
  offscreen con el directorio residual de los datos. La autenticación PAM y la matriz gráfica de D/D.1
  quedan fuera de esta fase. [Selección del tema](https://github.com/sddm/sddm/blob/v0.21.0/src/daemon/Display.cpp#L311-L326),
  [fallback del greeter](https://github.com/sddm/sddm/blob/v0.21.0/src/greeter/GreeterApp.cpp#L177-L198).
