# Changelog

## 0.9.0

### Sumi Settings

- New liquid look. The title bar, sidebar, footer and preview are one body whose edges melt into each other, controls are pills, and the mark of the current page or option is a drop that slides to it.
- New colors, Minimaru and Minimaru Light, following the desktop's dark or light mode, and a new icon that the title bar shows too.
- Whatever comes in goes out the same way: the preview, the sidebar, menus, messages and the window itself leave with their entrance in reverse. Before, most of them vanished at once.
- With the optional `cava` installed, the edge of the liquid moves with the music that is playing. A button in the title bar turns it off. It listens to the audio output, never the microphone, and only runs while the window can be seen.
- Reduced motion keeps everything still. With Qt's software renderer the edges are straight and still.

### Validation

- Tested with a real `cava` on a virtual audio output, with the GPU renderer in an isolated compositor and with automated tests, which also check the contrast of the new colors in dark and light.

### Compatibility

- The login screen, the settings, JSON API 1 and the administrative history format are unchanged; only Sumi Settings is different.
- `cava` is a new optional dependency of the editor. The choice to follow the music is saved in `~/.config/sumi-sddm-editor/`.
- Upgrade the theme and the editor in one transaction: the editor depends on the exact matching version.

## 0.8.0

### Greeter

- Slow waves run around Login Edge. They swell as you type, speed up while SDDM checks the password and turn to the error color when it fails. `animations=false` and the software renderer keep them still. Six new settings control them: `waves`, `waveSize`, `waveSpeed`, `waveOpacity`, `waveColor` and `waveReact`.
- Fields and buttons are plates with a thin outline instead of pills. The chosen session is a solid plate, and the clock's colon and weekday use the accent color.
- A resting mouse pointer no longer counts as activity. Qt repeats its events whenever the scene changes, which could keep a half-typed password from being cleared by `notchIdleCollapse`.
- System accounts that SDDM lists as people, such as Nix's `nixbld1` to `nixbld32`, are not offered.
- With more than seven accounts SDDM gives everyone the generic avatar. The greeter now looks for the AccountsService one instead.
- With more than one keyboard layout, Login Edge shows them. On X11 it marks the active one; on Wayland it shows the keys that switch them, if the greeter may read the X11 keyboard file.

### Wayland greeters and Ryoku

- Sumi works with Ryoku's Weston kiosk greeter. See the README for what each one controls.
- Every view has the login form on Wayland. Weston can stack the windows of all screens on one output, and with `multiMonitor=primary` the visible one could be a view without a form.
- The greeter asks for 8 bits per color channel on Wayland. Under Weston, Qt could pick a 16-bit format that showed bands in the background.
- The greeter draws its own pointer on Wayland, where Weston may not show one.

### Validation

- Used to log in through Ryoku's greeter on a physical host with two monitors, including a build with the waves. The wave settings were tested with the real greeter in test windows and with automated tests.

### Compatibility

- JSON API 1 and the administrative history format are unchanged. There are six new settings, all in the Login Edge group; existing ones keep their names, ranges and defaults.
- Versions before 0.8.0 reject the new settings. Before going back, run `sumi-sddm config unset waves waveSize waveSpeed waveOpacity waveColor waveReact` and `sumi-sddm system apply`.
- Upgrade the theme and the editor in one transaction: the editor depends on the exact matching version.

## 0.7.2

### Greeter

- The greeter decides which screen is primary from Qt's live screen list. SDDM sets that value only when it creates each screen's view, so a primary change with the greeter open could leave the login form on the wrong screen with `multiMonitor=primary`.
- A screen that keeps losing the keyboard stops reclaiming it after three tries, until things are calm for a few seconds. Two screens can no longer bounce the keyboard between them and split a password.
- Each screen's view logs its output name, the screen count and whether it is primary, shows the form and owns the keyboard, at start and whenever one of those changes. The line contains no user data.

### Validation

- Tested on a physical CachyOS host with two monitors. Outputs were turned off and on in the greeter's X server, including the primary one, with `multiMonitor=primary` and `multiMonitor=all`. See the [multi-monitor report](docs/audits/MULTIMONITOR-HW-2026-12-07.md).

### Compatibility

- JSON API 1, the settings schema and the administrative history format are unchanged. Upgrade the theme and the editor in one transaction: the editor depends on the exact matching version.

## 0.7.1

### Greeter

- With several screens and `multiMonitor=all`, the keyboard follows the mouse: moving the pointer over a screen with the login form gives that screen the keyboard, without a click. A resting pointer does not move it, and with `multiMonitor=primary` the other screens never take it.

### Notes for multi-monitor X11 greeters

- SDDM's X server has no layout of its own, so it may order the screens differently from your desktop, pick another primary screen and run every monitor at its preferred mode (often 60 Hz). An `xrandr` line in `/usr/share/sddm/scripts/Xsetup` sets the order, the primary screen and the refresh rates. Unplugging a cable does not remove a screen from the X11 greeter.
- With monitors at different refresh rates, Qt 6.12 paces every animation by the primary screen. If animations feel heavy, `GreeterEnvironment=QSG_USE_SIMPLE_ANIMATION_DRIVER=1` in a file under `/etc/sddm.conf.d/` lets each screen animate at its own rate.
- Validated on a physical CachyOS host with two monitors (200 Hz and 75 Hz). See the [multi-monitor report](docs/audits/MULTIMONITOR-HW-2026-12-07.md).

### Compatibility

- JSON API 1, the settings schema and the administrative history format are unchanged. Upgrade the theme and the editor in one transaction: the editor depends on the exact matching version.

## 0.7.0

### Security

- Privileged changes to SDDM and the installed theme use a locked transaction with a recovery journal. The helper validates configuration and wallpaper bytes before applying them.
- The journal summary checks the trusted UIDs of the SDDM daemon and greeter. Authentication summaries omit usernames.

### Stability and recovery

- The next privileged operation checks an interrupted transaction and reports whether it completed, reverted, or needs attention. `system probe` can trigger recovery while checking the theme.
- The administrative history tracks applied states and their parent snapshots. Consecutive rollbacks walk back through that chain. The original SDDM configuration is protected from pruning.
- The first operation that prepares administrative state imports legacy backups into format 2 and keeps `backups/` intact. Skipped entries are recorded for inspection.
- Wallpaper replacement preserves the previous usable image if the update fails. Package upgrades preserve local settings, applied configuration, wallpapers and administrative data.

### Greeter and authentication

- The greeter avoids submitting a second login while PAM is still handling the first request. Focus and layout handling are more robust when creating or resizing the greeter window.
- The optional Qt Virtual Keyboard follows SDDM configuration. The greeter continues to load when the keyboard module is absent.
- Unreadable avatars fall back to initials without failing the theme probe. Avatar writes use a separate temporary PNG for each AccountsService request.

### Sumi Settings

- The Black Frost editor reports the installed theme, the selection in SDDM, service state and whether the running greeter has pending changes.
- Unknown states and privileged-operation timeouts have distinct messages. The editor waits for in-flight system operations and refreshes the observed state.

### CLI

- `system status` distinguishes the selected display manager, SDDM running state, configured theme and applied settings. Indeterminate observations are reported as `null` where applicable.
- Operational failures and external command timeouts produce structured API 1 diagnostics. When a privileged operation times out with an unknown outcome, check the state and history before retrying.
- `system log` distinguishes the greeter runs within a boot and checks `custom` only when it can compare a run against the current applied configuration. Exit 1 with `ok: true` indicates a Sumi greeter issue somewhere in the requested boot.

### Shell completions

- Native Fish, Bash and Zsh completions are generated from the CLI definitions and settings schema. The main package installs all three.

### Packaging

- The theme and the optional Sumi Settings editor ship as `0.7.0-1` split packages. The editor depends on the exact matching version of the theme.
- The package hooks preserve administrator settings and warn when removing a theme still selected by SDDM. Qt Virtual Keyboard and AccountsService are optional dependencies.

### Integration

- Sumi Shell can use Sumi SDDM through the API 1 CLI. The theme, CLI and standalone editor work independently of Sumi Shell and Quickshell.

### Compatibility

- JSON API 1 and the 0.6.5 settings schema are retained. The administrative history uses format 2.
- Before upgrading from `0.6.5-1`, keep both previous packages if the editor is installed. Back up the user's Sumi profile, the applied settings and wallpapers, the SDDM selection and `/var/lib/sumi-sddm`. Upgrade the theme and editor in one transaction when both are installed.
- Reinstalling `0.6.5-1` only restores the program files. A full downgrade also requires restoring the pre-upgrade administrative state and settings from backup. See [recovery](docs/RECUPERACION.md#5-volver-a-065-1-o-alternar-versiones).
- The packages were built and tested in an isolated Arch Linux root. The integrated upgrade and graphical PAM login were tested on CachyOS in the `archlinux` VM. A physical CachyOS host with Qt 6.12.0 verified the upgrade, administrative migration and login to Hyprland on Wayland. See the [G2 report](docs/audits/STABILITY-SECURITY-PHASE-G2-2026-11-30.md) for the validated scope and remaining limitations.
