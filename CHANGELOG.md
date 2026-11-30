# Changelog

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
