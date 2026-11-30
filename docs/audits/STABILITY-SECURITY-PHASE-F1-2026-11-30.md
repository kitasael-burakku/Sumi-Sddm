# Fase F1 · Completado nativo de la CLI

## Inventario del parser

`build_parser()` declara el mismo `argparse` que usa la CLI. En la raíz sólo se admite
`-h` / `--help`. Cada subparser ofrece su propio par de ayuda. Las opciones locales van
después del comando o subcomando que las declara. No hay alias de comandos. El otro par de
nombres corto y largo es `-v` / `--verbose`, en `smoke`.

| Comando | Subcomandos y argumentos posicionales | Opciones locales además de ayuda |
| --- | --- | --- |
| `version` | — | `--json` |
| `config` | `path`, `schema`, `show`, `fonts`, `get CLAVE`, `validate [ARCHIVO]` | `--json` |
| `config` | `set CLAVE=VALOR …`, `unset CLAVE …`, `reset`, `restore` | `--json`, `--expect HUELLA` |
| `config` | `edit` | — |
| `wallpaper` | `set ARCHIVO`, `clear` | `--json`, `--expect HUELLA` |
| `wallpaper` | `info` | `--json` |
| `avatar` | `set ARCHIVO`, `info`, `clear` | `--json` |
| `system` | `status`, `probe`, `apply`, `reset`, `rollback`, `activate`, `deactivate [TEMA]` | `--json` |
| `system` | `log` | `--json`, `--boot N` (entero, por defecto 0) |
| `install` | — | `--user` o `--status` (exactamente una), `--json` |
| `uninstall` | — | `--user` (obligatoria), `--json` |
| `preview` | — | `--out ARCHIVO`, `--scenario ESCENARIO`, `--size ANCHOxALTO`, `--backend BACKEND`, `--json` |
| `try` | — | `--yes` |

Los cuatro comandos de grupo requieren subcomando. `--expect` recibe una huella hexadecimal
de 32 caracteres. `config set` y `config unset` aceptan una lista posicional de uno o más
elementos. La completion ofrece claves canónicas del esquema para `get` y `unset`, y claves con
`=` y valores enumerados o booleanos para `set`. Las completions respetan `--` en los
subcomandos finales. Por ejemplo, `avatar set -- -foto.png` acepta y completa la ruta como
argumento posicional. El separador no abre un contexto de subcomandos.

`preview --backend` ofrece `auto`, `software` y `opengl`. `--scenario` usa las 16 opciones de
`SCENARIOS` en el parser, de `compact` a `secondary`. El selector de resolución admite texto
`ANCHOxALTO`. Las rutas de `config validate`, `wallpaper set`, `avatar set` y `preview --out`
se completan desde el sistema de archivos.

### Comandos de desarrollo

El parser conserva estos comandos para el checkout. Las tres completions de distribución
consultan la misma lista `DEV_COMMANDS` que restringe esos comandos en la CLI instalada.

| Comando | Argumentos y opciones locales además de ayuda |
| --- | --- |
| `gen` | `--check` |
| `lint` | — |
| `test` | `--backend BACKEND` repetible |
| `render` | `--out DIRECTORIO`, `--scenario ESCENARIO`, `--size ANCHOxALTO` y `--backend BACKEND` repetibles, `--config JSON` con JSON en línea |
| `smoke` | `--backend BACKEND` repetible, `--user-conf ARCHIVO`, `--with-user-config`, `--expect-custom N`, `--seconds N`, `--screens N`, `-v` / `--verbose` |
| `check` | — |

En desarrollo, `BACKEND` admite `software` y `opengl`. `render --scenario` comparte la
enumeración de `preview`. Un solo `--size all` expande las resoluciones de referencia.
El helper privilegiado tiene un ejecutable propio. Sus verbos quedan fuera del árbol de
subcomandos de la CLI de usuario.

## Generación y distribución

`tools/sumiconf/completions.py` recorre las acciones, subparsers, grupos de exclusión, aridades
y elecciones de `argparse`. El adaptador concentra el acceso a estructuras internas de la
biblioteca. Las anotaciones de archivo, directorio, clave y asignación viven en las declaraciones
de los argumentos. Las descripciones proceden de `help` y los valores de los ajustes se
leen de `schema/config-schema.json`. El generador conserva el orden del parser y del esquema.
`sumi-sddm gen --check` informa de archivos omitidos o desactualizados con salida 1 y sin
escribirlos, junto con los artefactos QML y la documentación generada.

| Shell | Archivo generado en `packaging/completions/` | Ruta en el paquete |
| --- | --- | --- |
| Fish | `sumi-sddm.fish` | `/usr/share/fish/vendor_completions.d/sumi-sddm.fish` |
| Bash | `sumi-sddm` | `/usr/share/bash-completion/completions/sumi-sddm` |
| Zsh | `_sumi-sddm` | `/usr/share/zsh/site-functions/_sumi-sddm` |

Fish registra subcomandos, descripciones y opciones con `complete` y usa sus funciones
nativas de rutas. Bash usa la carga diferida de bash-completion, `COMPREPLY` y la resolución
de rutas de Readline. Zsh usa `#compdef`, `_arguments`, `_describe` y `_files`. `pkg-config`
confirmó los destinos de Fish y Bash, y `fpath` confirmó el de Zsh. Coinciden con las rutas
que usa Arch en otros paquetes.
[Lista de archivos de skim en Arch](https://archlinux.org/packages/extra/x86_64/skim/files/)

El paquete principal entrega los tres archivos con modo `0644`. Pacman gestiona sus
archivos al instalar o retirar el paquete. Fish, bash-completion y Zsh siguen fuera de las
dependencias del tema y del editor. La activación usa el mecanismo habitual del shell,
incluido `compinit` en Zsh.

## Seguridad y validación

Los candidatos de comandos y opciones están en los archivos empaquetados. Tab sólo procesa
texto de la línea y, cuando corresponde, enumera rutas locales mediante el shell. Podar
opciones según el contexto tampoco ejecuta la CLI. La generación lee código y esquema
locales y funciona sin red.

- Diez pruebas focalizadas cubren correspondencia con el parser real, cambios al árbol
  sin editar las plantillas, generación determinista con semillas distintas, detección de
  archivos ausentes o desactualizados, sintaxis y ausencia de invocaciones administrativas.
- Se verificaron Fish 4.9.3, Bash 5.3 con bash-completion 2.18 y Zsh 5.9.2. Las pruebas de
  candidatos de Fish y Bash usan ejecutables señuelo. Se comprobaron también el despacho
  de Zsh y casos de Readline con rutas entre comillas, valores unidos por `=` y rutas que
  empiezan con guion después de `--`, en terminales aisladas.
- Las pruebas de empaquetado comparan los bytes y permisos de los tres archivos en el
  paquete principal y comprueban su ausencia en el editor. `makepkg --check` construyó los
  dos paquetes y `pacman -Qlp` confirmó los tres destinos en `sumi-sddm`. En el árbol de
  construcción se omitió una prueba preexistente del helper que requiere historial de Git.
- La ronda completa de ambos bloques aprobó 315 pruebas Python, 78 QML del tema y 11 del
  teclado virtual por renderizador, en software y OpenGL con llvmpipe en un Xvfb privado.
  También pasaron `gen --check`, el lint de 26 archivos QML y `git diff --check`.

## Pendiente para F2

Queda la revisión interactiva exhaustiva de los tres shells, incluidas la carga automática
en sesiones reales, las configuraciones de completado personales y la edición con el cursor
en medio de una línea. Se escriben a mano los nombres instalados de temas, las huellas,
las resoluciones y los valores libres del esquema. Un archivo cuyo nombre empieza por
guion se puede escribir después de `--` o con prefijo `./`.
