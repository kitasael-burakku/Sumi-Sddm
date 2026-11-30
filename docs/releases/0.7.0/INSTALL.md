# Sumi SDDM 0.7.0 · Instalación, actualización y recuperación

## Instalar en Arch Linux

Desde el directorio con los dos paquetes y `SHA256SUMS`, comprueba los archivos y sus versiones.

```sh
sha256sum -c SHA256SUMS
pacman -Qip ./sumi-sddm-0.7.0-1-any.pkg.tar.zst ./sumi-sddm-editor-0.7.0-1-any.pkg.tar.zst
```

Si sólo quieres el tema y la CLI, y el editor no está instalado, usa este comando.

```sh
sudo pacman -U ./sumi-sddm-0.7.0-1-any.pkg.tar.zst
```

Si quieres el editor o ya lo tienes instalado, instala ambos paquetes en la misma transacción. El editor requiere exactamente `sumi-sddm=0.7.0-1`.

```sh
sudo pacman -U ./sumi-sddm-0.7.0-1-any.pkg.tar.zst ./sumi-sddm-editor-0.7.0-1-any.pkg.tar.zst
```

Pacman conserva la selección de tema existente. Puedes probar una vista previa con `/usr/bin/sumi-sddm preview`. Para usar Sumi en el siguiente greeter, aplica tus ajustes y activa el tema desde Sumi Settings o con `sumi-sddm system apply` y `sumi-sddm system activate`. [Requisitos y uso](../../../README.md#requisitos)

## Actualizar desde 0.6.5-1

1. Conserva una copia verificable de los paquetes previos, de los ajustes de usuario, de la configuración de SDDM, de los ajustes y fondos aplicados, y de `/var/lib/sumi-sddm`. El plan de abajo enumera los destinos.
2. Instala los paquetes correspondientes en una única transacción y comprueba el estado antes de realizar la primera aplicación. La actualización conserva los ajustes y fondos. La primera operación que prepara el estado administrativo importa los respaldos anteriores y conserva `backups/`.
3. Si quieres volver al estado que tenías con 0.6.5-1, reinstala los paquetes previos y restaura la copia de los datos. 0.6.5 desconoce el historial formato 2 y administra `backups/` con sus reglas anteriores. [Migración y vuelta a 0.6.5-1](../../RECUPERACION.md#5-volver-a-065-1-o-alternar-versiones)

## Plan de instalación controlada en el anfitrión

Plan pendiente de autorización. Ejecuta cada paso desde una terminal y conserva acceso a una TTY con una cuenta que pueda usar `sudo` antes de probar un greeter nuevo.

### 1. Inventario y compatibilidad

- Usa `pacman -Q` para registrar el tema, el editor si está instalado, `sddm`, `qt6-base`, `qt6-declarative`, `polkit`, `python`, `util-linux` y `systemd`. Si vas a usar el editor, comprueba `pyside6`, `shiboken6` y `hicolor-icon-theme`. Registra por separado los opcionales que utilices.
- Verifica que SDDM sea 0.21 o superior y que `/usr/bin/sddm-greeter-qt6` pertenezca al paquete instalado. Revisa que `ldd /usr/bin/sddm-greeter-qt6` no indique bibliotecas ausentes y que el editor tenga sus dependencias compatibles con el Qt 6 instalado. Registra la unidad efectiva con `systemctl status display-manager.service --no-pager`, la sesión activa con `loginctl` y la selección con `/usr/bin/sumi-sddm system status --json`. Si faltan requisitos o la transacción exige cambiar Qt, SDDM u otra dependencia, detén el plan.
- Ejecuta `command -V sumi-sddm` para detectar un lanzador de usuario anterior al del paquete en el `PATH`. Para verificar el candidato usa `/usr/bin/sumi-sddm`.

### 2. Respaldo y verificación previa

- Guarda en un directorio privado los paquetes de la **versión instalada**, el inventario y los SHA-256. Comprueba los nombres y versiones con `pacman -Qp`. Verifica que dispones de ambos paquetes anteriores si el editor está instalado.
- Crea un tar privado como root, con propietarios numéricos, permisos, ACL y atributos extendidos. Incluye los destinos presentes de la lista siguiente y anota los ausentes. Verifica el inventario con `tar -tf`, compáralo contra el disco (`tar -C / --compare -f`) y calcula su SHA-256. Usa rutas relativas a `/` dentro del tar. Amplía el inventario si `ThemeDir` o algún enlace hace que SDDM use destinos diferentes.

  | Destino | Contenido |
  | --- | --- |
  | `/etc/sddm.conf` y `/etc/sddm.conf.d/` | Selección y ajustes locales de SDDM |
  | `/usr/share/sddm/themes/sumi/theme.conf.user` | Ajustes aplicados |
  | `/usr/share/sddm/themes/sumi/backgrounds/` | Fondos aplicados |
  | `/var/lib/sumi-sddm/` | Estado, diario, historial, bloques y respaldos legados |

- Por cada usuario de Sumi, guarda `${XDG_CONFIG_HOME:-$HOME/.config}/sumi-sddm/` en un respaldo de usuario verificado. Incluye los fondos externos a los que apunte el perfil y registra los enlaces o archivos ausentes. Comprueba con el helper `status` como root que no quede `pendingTransaction` ni una operación administrativa en curso antes de tomar la copia definitiva.
- Verifica `SHA256SUMS`, metadatos y contenido de los paquetes definitivos. Revisa la transacción propuesta por `pacman -U`, con ambos paquetes juntos cuando corresponda. Continúa si se limita a los paquetes previstos.

### 3. Comprobaciones posteriores y prueba del siguiente greeter

- Comprueba `pacman -Q` y `pacman -Qkk` para los paquetes instalados. `/usr/bin/sumi-sddm version --json` debe indicar `0.7.0`, `api: 1` y `kind: "system"`. Abre Sumi Settings si está instalado y comprueba la versión en su página de sistema.
- Compara la selección de SDDM, la unidad y los datos respaldados antes de cualquier mutación. Consulta `config show`, `system status` y, si quieres comprobar la carga del tema, `system probe`. La sección [Estados desconocidos y recuperación](../../CLI-JSON.md#estados-desconocidos-y-recuperación) describe cuándo esperar y comprobar el diario.
- Usa primero la vista previa o la ventana `try --yes` cuando la sesión lo permita. Si has de activar Sumi, hazlo después de la copia y de las comprobaciones. Mantén el servicio en ejecución. Coordina la prueba del próximo greeter con los usuarios, guarda su trabajo, comprueba la TTY y la recuperación, y espera al siguiente cierre de sesión deliberado. Conserva registrada la sesión gráfica anterior y evita reiniciar SDDM como paso de prueba.
- Después del inicio de sesión, consulta `system log --json` y verifica el PID del greeter recién usado. Una incidencia histórica del mismo arranque puede producir salida 1 aunque el greeter nuevo esté correcto.

### 4. Recuperación completa

1. Si la pantalla bloquea el acceso, entra por la TTY. Usa `sudo /usr/lib/sumi-sddm/sumi-sddm-helper deactivate` para recuperar la selección anterior. Si el helper falla, elige un tema instalado o `Current=` en `[Theme]` de `/etc/sddm.conf` para usar el integrado de SDDM. Haz cualquier reinicio del servicio sólo tras acordar una ventana sin sesiones gráficas que proteger. [Recuperación desde TTY](../../RECUPERACION.md)
2. Para una vuelta completa verifica de nuevo los SHA-256 y el contenido de los respaldos y paquetes previos. En una ventana de mantenimiento, cuando ya no haya sesiones gráficas ni operaciones Sumi en curso, detén SDDM de forma controlada y reinstala con `pacman -U` el tema y el editor previos en una transacción si ambos estaban instalados. Si el editor se añadió en esta instalación, retíralo antes de reinstalar el tema anterior. En una instalación desde cero, retira sólo los paquetes Sumi que se añadieron.
3. Aparta en un directorio privado los destinos actuales de la tabla antes de extraer la copia. Así se conservan los datos posteriores para diagnóstico y no se mezclan historiales. Extrae como root desde `/`, con `--numeric-owner --acls --xattrs -xpf`, y deja ausentes los destinos que faltaban en el inventario. Restaura el perfil y los fondos del usuario por separado. Si hubo un cambio manual de emergencia en `Current`, la restauración repone el valor respaldado.
4. Verifica el tar restaurado con `--compare`, las ausencias del inventario, permisos, propietarios, `pacman -Qkk`, la versión de la CLI y la selección de SDDM. Repón el servicio al estado registrado. Comprueba el siguiente greeter con la TTY disponible y conserva las copias hasta confirmar el acceso.

## Propuesta AUR

El repositorio de trabajo tiene una receta local que lee archivos del checkout. Si se confirma el paquete base y su mantenimiento en AUR, prepara allí una receta dividida que descargue un archivo de fuente fijo de la versión aprobada y valide su suma. Usa `pkgver=0.7.0`, `pkgrel=1`, las mismas dependencias y `sumi-sddm=0.7.0-1` para el editor. Genera `.SRCINFO` con `makepkg --printsrcinfo` y valida la receta en una raíz limpia. La propuesta queda pendiente de revisión y autorización. [Manual de makepkg](https://man.archlinux.org/man/makepkg.8.en) · [Formato SRCINFO](https://man.archlinux.org/man/SRCINFO.5.en)
