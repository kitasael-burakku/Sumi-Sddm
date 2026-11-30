# Sumi-SDDM · F2 · Validación interactiva del completado

30 de noviembre de 2026 · Base `58334b3` · API 1 · `VERSION=0.6.5`

Las pruebas ejecutaron Fish 4.9.3, Bash 5.3.20 con bash-completion 2.18.0 y
Zsh 5.9.2 en PTY reales, con locale `C.UTF-8`. Cada sesión usó un directorio de trabajo,
un `HOME` y rutas XDG temporales. El banco pulsa Tab, lee el búfer del editor y, cuando
hay una selección, sustituye únicamente el nombre del ejecutable por un capturador de
`argv` delimitado por NUL. Los argumentos se contrastan con `build_parser()`. Cada
asignación enumerada o booleana generada pasa también por la validación estricta del
esquema. Los casos con ayuda verifican la salida 0 del parser.

## Compatibilidad

| Caso | Fish | Bash | Zsh |
| --- | --- | --- | --- |
| Carga instalada | Búsqueda automática en `vendor_completions.d`. | Gancho de bash-completion y carga diferida desde `completions/`. | `compinit` y búsqueda en `site-functions` por `fpath`. |
| Comandos y opciones | Candidatos del parser, con descripciones. | Candidatos del parser en Readline. Su listado estándar muestra los nombres. | Candidatos del parser, con descripciones. |
| Opciones usadas, excluyentes y repetibles | Filtra según el texto anterior al cursor. | Filtra también las opciones a la derecha del cursor. | Filtra también las opciones a la derecha del cursor. |
| Valores, claves y asignaciones | Contexto correcto, con `=` y sin él según el argumento. | Igual. | Igual. Una opción con valor puede insertar directamente `=`. |
| Cursor en medio de la línea | Conserva el resto de la línea y del archivo al completar. | Mantiene el sufijo existente y lo compara con los candidatos. | Conserva el cierre de comillas y separa el argumento siguiente. |
| `--` y rutas | Admite nombres que empiezan por guion tras el separador o en `--out=VALOR`. | Igual. | Igual. |
| Contextos sin ruta, opciones desconocidas e interfaz de desarrollo | Los casos de la prueba dejan el búfer intacto. El listado de distribución sólo incluye los comandos públicos. | Igual. | Igual. |

El inventario contrasta todas las opciones, aridades y elecciones con el parser de
distribución. Los casos interactivos cubren los niveles de ayuda, los modos obligatorios
de `install` y `uninstall`, el archivo opcional de `config validate`, el archivo
obligatorio de `avatar set` y `wallpaper set`, y el entero negativo de `system log
--boot`. Una opción `append` se prueba con un parser de fixture para ejercer su
repetición sin incorporar un nuevo comando ni una nueva opción pública. La prueba de
Fish usa Tab para insertar y su listado nativo `complete -C` para capturar las
descripciones en una terminal `dumb` sin emulación gráfica del paginador.

## Fallos reproducidos y correcciones

| Reproducción | Corrección |
| --- | --- |
| Bash insertaba `$HOME`, `$(…)` y acentos graves activos dentro de un argumento entre comillas dobles. Confirmar la línea cambiaba el nombre o llamaba al señuelo. | La plantilla preserva las comillas existentes y protege su contenido. El capturador vuelve a recibir los bytes del nombre esperado. |
| La enumeración de rutas de Bash podía expandir un subíndice con aspecto de código al pulsar Tab. Las funciones nativas de rutas de Zsh también permiten expansión en prefijos de directorio y calificadores de glob. | Bash bloquea prefijos con caracteres de expansión antes de llamar al proveedor de rutas. Zsh limita la expansión del prefijo de directorio y el componente de usuario de `~`, y deshabilita los patrones del candidato durante esa llamada. |
| Readline duplicaba `ftware` al completar `so\|ftware`. Zsh añadía un espacio dentro de una ruta ya cerrada entre comillas. | Bash deja al editor el sufijo compatible y evita duplicarlo. Zsh suprime el espacio dentro de un cierre ya presente. |
| Las exclusiones podían ignorar un argumento situado después del cursor. También se ofrecían rutas tras una opción desconocida y claves después de interrumpir la lista posicional con una opción. | Bash y Zsh consideran las opciones a la derecha. Los tres comprueban las opciones anteriores y dejan de ofrecer otra clave después de una interrupción que `argparse` rechaza. |
| Los candidatos de ruta podían entregar un nombre con guion inicial donde el parser esperaba una opción. | Fish y Bash añaden `./` al mostrar ese nombre en el contexto ambiguo. Zsh lo ofrece al escribir `./` o cuando la sintaxis ya identifica un valor literal. Los tres conservan la forma exacta después de `--` y de `--out=`. |
| El separador antes del nombre de un subcomando desactivaba las sugerencias en Fish y Bash, aunque el parser sí acepta esa colocación. | Fish y Bash permiten elegir el subcomando después del separador. El análisis de contexto reinicia las opciones al entrar en él. |

Los cambios se hicieron en las plantillas y el generador. El código público de la CLI y
el esquema quedan en su revisión de F1. Las rutas se comprueban como argumentos en
`avatar set -- ARCHIVO`, `preview --out ARCHIVO` y `preview --out="ARCHIVO"`.
El corpus incluye espacios, comillas simples y dobles, acentos, japonés, guion inicial,
dólar, paréntesis, barra invertida, `=`, `:`, un archivo de nombre largo y un archivo
dentro de un directorio oculto.

## Seguridad

Se usaron señuelos para la CLI, el helper, `sudo`, `pkexec`, `systemctl`, `busctl`,
`journalctl`, `curl`, `wget`, `ssh`, `nc`, `ip` y `ping`. Un señuelo adicional
marca cualquier ejecución procedente del contenido de un nombre o de la línea. El
conjunto cubre sustitución de comandos, acentos graves, subíndices, calificadores de
glob y líneas incompletas. Se compararon los bytes de fixtures de configuración,
fondos, avatar y estado, además de la instantánea administrativa del banco de paquetes.

Las pruebas de contenido de Zsh llaman al widget nativo `complete-word`. En el banco
también se reprodujo que `expand-or-complete`, asociado a Tab en una configuración
estándar de ZLE, puede expandir texto escrito directamente en la línea antes de
despachar una completion. Ocurre incluso cuando el texto alude al señuelo. Una ruta
insertada por la completion llega escapada al capturador con el Tab ordinario. El
paquete entrega únicamente la función de completado y conserva las teclas de ZLE.
[Widgets de completado de Zsh](https://zsh.sourceforge.io/Doc/Release/Completion-Widgets.html) ·
[Sistema de completado de Zsh](https://zsh.sourceforge.io/Doc/Release/Completion-System.html).

La copia Arch ejecutó la matriz con `strace -f` para llamadas de ejecución y red,
dentro de un namespace de red sin interfaces externas. La traza registró 448 intentos de `execve`, incluidos
209 del capturador y las ejecuciones previstas del banco y del arranque de los shells.
Fish intentó preparar su índice habitual de páginas de manual en el XDG temporal.
Bash-completion resolvió con `realpath` la ruta del señuelo al tratar un comando
incompleto. Los señuelos registraron cero ejecuciones y la traza registró cero llamadas
de red. Los hashes, permisos y propietarios de la instantánea del banco coincidieron
después del trazado. La traza está en `build/phase-f2/out/completions.strace`.

## Rendimiento

Medición aproximada en el anfitrión CachyOS con el mismo banco PTY para F1 y F2.
Se registró el arranque hasta el prompt, luego el primer Tab en una sesión fresca
y después 31 repeticiones por operación con la función cargada. Arranque y primer Tab
tienen siete muestras por shell. La prueba de rutas busca un prefijo único en 5.000
archivos locales. Se detiene el cronómetro al recibir el registro del editor, con un
coste de control PTY de 0,03–0,06 ms en mediana. Los valores son **p50 / p95 en ms**.

| Operación | Fish | Bash | Zsh |
| --- | ---: | ---: | ---: |
| Inicio de sesión aislada | 29,22 / 30,17 | 14,95 / 16,46 | 99,75 / 103,26 |
| Primer Tab con carga diferida | 6,41 / 6,55 | 2,30 / 2,43 | 3,04 / 3,40 |
| Subcomando | 7,79 / 8,79 | 0,50 / 0,59 | 1,82 / 1,98 |
| Clave | 10,55 / 11,10 | 0,58 / 0,61 | 1,99 / 2,15 |
| Valor enumerado | 10,64 / 11,56 | 0,91 / 1,05 | 1,97 / 2,13 |
| Otra clave en una lista | 13,93 / 14,71 | 0,62 / 0,67 | 1,98 / 2,15 |
| Ruta entre 5.000 archivos | 2,97 / 3,36 | 1,64 / 2,08 | 3,54 / 4,19 |

El inicio de Zsh incluye `compinit -D`. Fish pasó de 6,17 a 6,41 ms en la mediana del
primer Tab y de 13,38 a 13,93 ms en otra clave de una lista. La dispersión mide también
el planificador, el PTY y la E/S local. Se mantuvo la generación estática y el estado
local de cada invocación. Las mediciones completas y el script están en
`build/phase-f2/timing.json` y `build/phase-f2/measure.py`.

## Paquetes experimentales y ciclo de vida

`makepkg --check` se ejecutó como usuario de construcción de la copia de la raíz
Arch de E3 en la VM `archlinux`. El `pkgrel=5` y la marca `[TEST BUILD phase F2]`
pertenecen a esa copia. Se verificaron las firmas oficiales de los paquetes de shell y
observación con el llavero de Arch. Bash fue el único shell instalado en la primera
prueba. Fish y Zsh se instalaron por turnos con Bash del sistema base y sin
bash-completion. El paquete principal funcionó en los tres perfiles con el editor
ausente.

| Operación | Evidencia |
| --- | --- |
| Actualización desde `0.6.5-1` | Las tres rutas estaban ausentes antes de actualizar. Quedaron instaladas con bytes iguales a los artefactos generados, modo `0644` y propiedad `root:root`. Pacman las atribuyó al paquete principal. |
| Carga real por shell | Las sesiones de la matriz usaron los destinos de sistema. `sumi-sddm version --json` confirmó API 1 y `kind: system` fuera de las pruebas de Tab. |
| Reinstalación | Repite las comprobaciones de contenido y propiedad. Se conservan los perfiles, los ajustes de usuario y la instantánea administrativa. |
| Retirada | Desaparecen los tres archivos con sus entradas de propiedad. Se conserva la instantánea, incluidos los archivos de configuración de shell de prueba. |

Las dos comprobaciones de `pacman -Qkk` del paquete principal dieron **89 archivos,
0 alterados**. El subpaquete del editor carece de entradas de completado. Un shell
nuevo confirmó la retirada del lanzador. La VM mantuvo el mismo `InvocationID` de
SDDM y sus paquetes preexistentes y los de la raíz original de E3 pasaron `pacman -Qkk`.
Pacman conserva el aviso ya observado en E3 sobre `%INSTALLED_DB%`.

| Archivo en `build/phase-f2/out/` | SHA-256 comprobado en la VM y tras la transferencia |
| --- | --- |
| `sumi-sddm-0.6.5-5-any.pkg.tar.zst` | `eb12e3d5676a43cb4d386f6d53f9379b24e54a4a6a5ebd16673125ccbfdb6d89` |
| `sumi-sddm-editor-0.6.5-5-any.pkg.tar.zst` | `bd595be27c2f7f6c2011edee729cfe6c4e8703c01f8a3e2a5b74e37106d6c211` |

`build/phase-f2/arch-lifecycle.log` registra la construcción, las pruebas instaladas
y las transacciones. `state-before` y `state-after` contienen la comparación de los
fixtures y del estado administrativo. La copia de construcción omitió una prueba
preexistente que requiere historial de Git y las pruebas de Fish y Zsh al construir
en el perfil inicial de Bash. Se ejecutaron después en sesiones con los dos shells
instalados, incluida la ronda trazada.

## Suite y límites

Pasaron **15 pruebas focalizadas** de generación, sintaxis y completado, y la suite
final pasó **320 pruebas Python**, **78 QML del tema** y **11 del teclado virtual por
renderizador**. Se probaron software y OpenGL con Mesa llvmpipe en un Xvfb privado.
También pasaron `gen --check`, el lint de 26 QML y `git diff --check`. La suite
conservó los avisos preexistentes de recursos de Python. El registro está en
`build/phase-f2/suite.log`.

- Fish entrega al completador sólo el proceso hasta el cursor. Al editar una opción
  con otra excluyente escrita a su derecha, puede ofrecer una combinación que el parser
  rechazará. La exclusión funciona cuando la opción existente está a la izquierda.
- Un `--` antes del subcomando puede ocultar opciones posteriores por el tratamiento
  nativo del separador en Fish y Zsh. La forma `avatar set -- ARCHIVO` se probó
  en los tres shells.
- Las completions ofrecen nombres canónicos. La resolución de abreviaturas de
  `argparse` y la validación definitiva de una línea ejecutada siguen en la CLI.
  Temas instalados, resoluciones, huellas y valores libres se escriben a mano.
- Los prefijos de ruta con sintaxis de expansión activa pueden quedar sin completar.
  Los nombres que contienen esos caracteres se pueden seleccionar desde un prefijo
  literal anterior. La seguridad del widget de expansión explícita de Zsh depende de
  la configuración del shell.
- La matriz cubre las versiones indicadas, `C.UTF-8` y archivos locales. Las opciones de
  estilo o widgets personalizados de los shells pueden cambiar las listas visibles y
  el comportamiento de edición.
