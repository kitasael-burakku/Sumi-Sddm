# Sumi-SDDM · E3 · Migración, compatibilidad y recuperación

30 de noviembre de 2026 · Base `75d95c1` · API 1 · `VERSION=0.6.5`

## Hallazgos y correcciones

| Severidad | Hallazgo confirmado en la base | Corrección |
| --- | --- | --- |
| Media | El helper ordenaba los drop-ins por código de caracteres. SDDM daba precedencia a archivos distintos según el locale. | Se resuelve cada clave por niveles de precedencia. Entre drop-ins con prefijos de dos cifras distintos, gana el prefijo mayor. Si el orden importa y depende del locale, el valor queda desconocido. Si los valores coinciden, se informa el valor y se deja `decidedBy: null`. |
| Media | `Current=sumi` se consideraba el tema del paquete incluso con un `ThemeDir` que apuntaba a otro árbol. El editor de `Current` también interpretaba algunas cabeceras y comentarios de forma distinta al lector real. | `status`, `activate`, `deactivate` y el aviso de retirada usan el mismo lector. La activación exige que el directorio sirva el tema instalado. La desactivación explícita comprueba el tema alternativo en el directorio configurado. El lector y la edición de `Current` comparten las reglas relevantes de SDDM. |
| Media | Una fecha `NaN` de un manifiesto legado provocaba un `ValueError` y detenía toda la importación. Con una edición administrativa intermedia, un tema previo vacío (`Current=`) se trataba como si no hubiera un valor anterior. | La migración valida las fechas antes de ordenar o convertir manifiestos. Registra las entradas dañadas en `migrated.skipped` y conserva las originales. La desactivación distingue el valor vacío de un valor ausente y mantiene las ediciones administrativas ajenas a la selección. |
| Media | L9 y H6 · Un fallo al guardar el INI dejaba la configuración apuntando a un fondo borrado o sobrescrito. Un fallo durante la copia dejaba el temporal. La copia sincronizaba el archivo, pero faltaba sincronizar su directorio. | Se publica primero la imagen mediante temporal, `fchmod`, `fsync`, cambio de nombre y `fsync` del directorio. El INI se guarda después, y sólo entonces se retiran las copias gestionadas que sobran. Si el nombre habitual está reservado por el INI o por `.prev`, se usa un nombre alternativo. Settings admite rutas relativas que empiezan por guion. |
| Baja | L10 · Dos operaciones simultáneas sobre avatares podían enviar la misma imagen a AccountsService. | Reproducido con dos llamadas bajo el mismo UID, una barrera en el recorte y AccountsService simulado. Ambas enviaron la imagen de la segunda llamada. Queda pendiente en la ruta de avatares. |

## Lector y contrato de selección

El banco compiló `ConfigBase::load()` y `loadInternal()` de SDDM 0.21.0 con Qt 6.12.0 y repitió el
contraste con Qt 6.12.1 oficial de Arch. Se leyó primero `/usr/lib/sddm/sddm.conf.d`, después
`/etc/sddm.conf.d` y por último `/etc/sddm.conf`, con sobreescritura por clave. En la reproducción de Arch,
`Z.conf` fijaba `Current=sumi` y `a.conf` fijaba `Current=elarun`. El lector upstream eligió
`elarun` con locale `C` y `sumi` con `en_US.UTF-8`. El lector anterior declaraba conocido el
resultado de Python. En E3, ese caso devuelve `active: null`, `activeTheme: null` y
`themeSelectionKnown: false`. [Lector upstream de SDDM](https://github.com/sddm/sddm/blob/v0.21.0/src/common/ConfigReader.cpp#L128-L225).

Un `/etc/sddm.conf` con BOM, comentarios `#`, `Current=sumi` y `ThemeDir=/srv/sddm` prevaleció
en los dos lectores comprobados. E3 devuelve `activeTheme: "sumi"` y `active: false` para ese árbol
distinto. Las pruebas Python cubren drop-ins de ambos niveles, nombres con y sin extensión, entradas ocultas
y enlaces, una ruta que identifica el mismo tema instalado y la prioridad independiente de las dos claves.
Una fuente ilegible o no regular queda como desconocida para las claves que podría determinar. Una
asignación legible de mayor prioridad permite resolver su clave. El parser sigue el comportamiento de SDDM
al ignorar líneas que éste no interpreta como asignaciones.

El campo adicional `themeDir` y el estado desconocido se documentan en el [contrato API 1](../CLI-JSON.md).
`status` informa de la selección en disco. `greeterPending` conserva la comprobación de E2 mediante los
procesos observables y admite rutas absolutas que apuntan al mismo tema. La lectura conserva la configuración
del administrador y la operación manual de activar sólo edita `Current`. Se mantiene la posibilidad de
aplicar ajustes con SDDM inactivo.

## Migración y recuperación

Se reutilizaron las pruebas del [bloque 1.2](STABILITY-SECURITY-BLOCK1.2-2026-11-29.md), el
[bloque 1.3](STABILITY-SECURITY-BLOCK1.3-2026-11-29.md) y la
[fase E1](STABILITY-SECURITY-PHASE-E1-2026-11-30.md) sobre transacciones, ausencia de archivo, copias
administrativas y conservación al retirar el paquete. E3 añadió pruebas para manifiestos con `NaN` y
desbordamiento, una configuración modificada tras activar y un estado futuro `format: 3`. Ese estado
rechaza operaciones sobre el historial y conserva el archivo original y los datos aplicados. La primera
operación que prepara el historial importa las entradas válidas al formato 2. La instalación, la consulta
de estado y la retirada conservan las copias legadas.

La [guía de recuperación](../RECUPERACION.md) diferencia reinstalar paquetes antiguos de recuperar el
estado administrativo completo. La recuperación completa usa un respaldo verificado y conserva por
separado los archivos reemplazados y los ajustes personales. La CLI anterior puede leer los ajustes con
un fondo local llamado `user-<id>.<ext>`. Para aplicar desde esa versión hay que volver a preparar el
fondo con ella. E3 normaliza el nombre a `backgrounds/user.<ext>` al enviar la solicitud al helper de
API 1, de modo que el formato aplicado y el historial conservan su representación.

Ante `ENOSPC`, las pruebas distinguen una copia parcial del fallo al guardar el INI. Verifican el
fondo previo, el respaldo `.prev`, el orden de publicación y la propiedad y el modo `0644` de las
copias. Un fallo posterior al cambio de nombre puede dejar una imagen publicada sin referencia. Se
conservan las referencias anteriores y una operación exitosa posterior limpia los archivos gestionados
que ya no están referenciados. Un respaldo ilegible impide podar esas imágenes.

## Consolidación de E2

| Repositorio | Commit local | Evidencia |
| --- | --- | --- |
| Sumi-Shell | `fb9ad35 fix: distinguish SDDM integration states and failures` | El parche pasó `git apply --check` y coincidió con el diff final de cuatro archivos. El banco del servicio pasó 19 casos con respuestas antiguas y actuales, ausencia y fallos de la CLI. |
| Quickshell | `12b0227 test: update SDDM integration test fixtures and paths` | El diff de los seis archivos de los bancos coincidió con el parche de E2. El banco de ventanas registró 3 comprobaciones con CLI ausente, 18 con fixtures de Settings y 48 con integración, sin avisos QML ni cambios en el archivo de ajustes de cada banco. |

Las pruebas usaron copias aisladas. La sesión gráfica conservó su instancia de Quickshell. El editor
y la CLI de Sumi-SDDM conservan su independencia de Sumi Shell.

## Compatibilidad con Arch y CachyOS

La VM `archlinux` ejecuta CachyOS. Dentro de ella se preparó una raíz temporal x86_64 con los
repositorios oficiales `core` y `extra` de Arch y verificación de firmas. La raíz devuelve `ID=arch`
y usa sus propios binarios de pacman y del entorno de construcción. Comparte el kernel de la VM.
La prueba de arranque del greeter usa el binario instalado de SDDM en modo offscreen. La validación
del ciclo de paquetes ocurre dentro de esa raíz.

| Componente | Comprobación en Arch |
| --- | --- |
| SDDM y polkit | SDDM `0.21.0-7` es propietario de `/usr/bin/sddm-greeter-qt6`. polkit `128-1` proporciona `/usr/bin/pkexec`. La política del proyecto se instala en `/usr/share/polkit-1/actions/`. |
| Qt y Python | Qt Base y Declarative `6.12.1-1`, Python `3.14.10-1`, PySide6 y shiboken6 `6.12.0-4`. Funcionaron el backend del editor y la carga QML de la prueba del paquete. El tema base se puede instalar solo. |
| Opcionales | `qt6-virtualkeyboard`, `qt6-imageformats` y `qt6-svg` disponibles en `extra` en versión `6.12.1-1`. `accountsservice` disponible en `26.27.3-1`. El teclado conserva su condición opcional y se comprueba con ambos renderizadores en la suite general. |
| Herramientas | `setpriv` pertenece a `util-linux` y `ps` a `procps-ng`. Los metadatos de ambos subpaquetes mantienen las dependencias de E2. |

[Paquete oficial de SDDM](https://archlinux.org/packages/extra/x86_64/sddm/) ·
[Paquete oficial de PySide6](https://archlinux.org/packages/extra/x86_64/pyside6/) ·
[Módulo QtVirtualKeyboard](https://archlinux.org/packages/extra/x86_64/qt6-virtualkeyboard/).

### Ciclo de paquetes en la raíz Arch

| Caso | Resultado |
| --- | --- |
| Instalación inicial y retirada del tema solo | `version --json` devolvió API 1 y `kind: system`. `pacman -Qkk` verificó 79 archivos del tema, sin alteraciones. La instalación y la retirada conservaron ausentes la configuración aplicada, el historial y el enlace del gestor. |
| Estable `0.6.5-1`, actualización y reinstalación | El helper estable aplicó dos fondos con el greeter real en modo offscreen. La actualización y la reinstalación de ambos paquetes `0.6.5-4` conservaron exactamente el tar de referencia con `/etc/sddm.conf`, la configuración aplicada, el fondo y el estado legado. |
| Migración y rollback | Un fondo con el nombre de entrada `-third.png` se guardó con nombre alternativo y se aplicó con la representación canónica. La primera aplicación migró dos manifiestos. Registró y conservó el SHA-256 del manifiesto con `NaN`. El rollback restauró el segundo fondo, verificado byte a byte. |
| Falta real de espacio | Un tmpfs de 64 KiB devolvió `ENOSPC` al editar el fondo. La CLI devolvió código `io` y salida 1. Coincidieron ambos SHA-256 anteriores, del fondo y del INI. No quedó un temporal de la copia. |
| Estado futuro | `reset` devolvió `invalid` y salida 1 ante `format: 3`. Coincidieron los SHA-256 del estado, de la configuración aplicada y del fondo. |
| Retirada y reinstalación con `ThemeDir` personalizado | Con `Current=sumi` y `ThemeDir=/srv/sddm-e3`, la retirada dio el aviso de conservación sin atribuir la selección al Sumi del paquete. El tar administrativo coincidió tras retirar y reinstalar. Siguió ausente el enlace del gestor. |
| Integridad final | `pacman -Qkk` informó 79 y 46 archivos, con cero alterados, para el tema y el editor. El helper instalado es `root:root 0755`. El lector y la política de polkit son `root:root 0644` y pertenecen al paquete del tema. |

Al terminar se verificaron otra vez el SHA-256 del respaldo de E1, los hashes administrativos y el
`InvocationID` y estado de SDDM de la VM CachyOS. Su propio `pacman -Qkk` dio cero archivos alterados
en ambos paquetes preexistentes.

## Pruebas y paquetes experimentales

| Validación | Resultado |
| --- | --- |
| Pruebas focalizadas | Estado y uso del helper, migración, detección de greeter, empaquetado, argumentos de Settings y cinco pruebas de durabilidad del fondo. |
| `makepkg --check` en Arch | Esquema correcto. 92 pruebas del helper aprobadas y una omitida en la copia de construcción porque exige un commit previo de Git. También pasaron 23 de empaquetado, 5 de fondos y 45 del backend de Settings. La primera construcción detectó una suposición del test de presupuesto sobre el tamaño de PNG comprimido. El fixture ahora calcula el límite a partir de los bytes reales, con la misma cobertura de poda y deduplicación. |
| `namcap` 3.6.0 | Se compararon E2 y E3 con la misma base de paquetes, incluyendo una copia sin las entradas de Sumi. Coinciden los mensajes de `$startdir`, mantenedor, dependencias del paquete dividido, lanzadores y QtVirtualKeyboard no instalado. El aviso adicional de E3 corresponde a `sumiconf.sddm_config`, que está en el paquete y se importó en las pruebas del helper instalado. |
| Suite general | 300 Python, 78 QML del tema y 11 de QtVirtualKeyboard por renderizador. Se usaron software y OpenGL con llvmpipe en un Xvfb privado. Pasaron el esquema generado, el lint de 26 QML y `git diff --check`. Se conservan los avisos de recursos de las pruebas de procesos y PySide6. |

Los paquetes y las evidencias se guardaron fuera de Git en `build/phase-e3/`. Los paquetes llevan
`[TEST BUILD phase E3]` en la descripción. El `pkgrel=4` pertenece a la copia de construcción.

| Archivo | SHA-256 comprobado en la VM y tras la transferencia |
| --- | --- |
| `sumi-sddm-0.6.5-4-any.pkg.tar.zst` | `aebf0c8d1bb2a8d1c0d4c854707a8a1029ea3f2ecb55c058cca969fdde922f93` |
| `sumi-sddm-editor-0.6.5-4-any.pkg.tar.zst` | `7aaf103b5421e99cdff648e9d794462ce52f4c9b3c6b5a21f1c84846a53b032b` |

El bootstrap dejó avisos de locale y del hook de initramfs en la raíz temporal. El pacman de Arch también
avisó sobre el campo `%INSTALLED_DB%` que dejó el pacman de CachyOS al preparar la base inicial. Ambos
paquetes se construyeron e instalaron con el pacman de Arch. Se conservan los diagnósticos del compilador
al construir el lector upstream de SDDM. La fase no repitió la matriz gráfica de D y D.1.

## Revisión de pendientes

| Hallazgo | Clasificación | Evidencia |
| --- | --- | --- |
| L9 | Resuelto | Copia parcial, fallo al publicar, manejo de rutas relativas con guion y conservación del fondo seleccionado. La sintaxis CLI documentada es `wallpaper set -- -archivo.png`. |
| L10 | Reproducido y pendiente | Las dos operaciones simultáneas sobre el avatar comparten un archivo de caché y pueden enviar la imagen equivocada bajo el mismo UID. La ruta de AccountsService quedó fuera de las correcciones de fondos. |
| L13 | Resuelto | La integración versionada y sus bancos usan `~/Projects/Sumi-Shell`. El singleton de referencia conserva su formateador Qt para funcionar fuera de Shell. |
| H6 | Resuelto | Se sincronizan los archivos y sus directorios al publicar y retirar fondos. La prueba de falta de espacio y las pruebas de regresión comprobaron qué datos se conservan. |

## Riesgos residuales

- La precedencia de los nombres ambiguos depende del locale y la versión de Qt del daemon. E3 devuelve
  un estado desconocido cuando ese orden puede cambiar el resultado. La lectura tampoco observa la
  configuración mantenida en memoria por el daemon. `greeterPending` conserva las limitaciones de
  observabilidad descritas en E2.
- Si falla la sincronización del directorio después de un cambio de nombre, el sistema de archivos
  decide qué sobrevivirá a un apagado. Se mantienen los archivos todavía referenciados. La inyección de
  errores y la prueba con espacio agotado verifican el estado visible inmediatamente después del fallo.
- La raíz Arch ejercita paquetes, librerías oficiales y el helper privilegiado, con el kernel de CachyOS
  y sin arrancar systemd como PID 1 propio. Quedan fuera de esa raíz el inicio completo de Arch y la
  interacción con un agente gráfico de polkit. Se conservan las evidencias de autenticación de E2.
