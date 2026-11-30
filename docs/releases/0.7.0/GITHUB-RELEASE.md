# Sumi SDDM 0.7.0

Sumi SDDM 0.7.0 adds transactional recovery for privileged changes and an administrative history you can roll back one step at a time. The first administrative change imports earlier backups and keeps the originals. Upgrading preserves your settings and backgrounds.

- The greeter avoids duplicate authentication requests while PAM is pending, handles focus and window changes more reliably, and falls back to initials when an avatar cannot be read. Qt Virtual Keyboard is optional.
- The Black Frost Sumi Settings editor and CLI distinguish SDDM service state, theme selection and pending greeter changes. The CLI reports timeouts and journal diagnostics in JSON API 1.
- Native completions ship for Fish, Bash and Zsh. Sumi Shell integration stays compatible, and Sumi SDDM runs independently.

## Install or upgrade

Verify the attached downloads with `sha256sum -c SHA256SUMS`. To install the theme and CLI, use `sudo pacman -U ./sumi-sddm-0.7.0-1-any.pkg.tar.zst`. If you use Sumi Settings, pass `./sumi-sddm-editor-0.7.0-1-any.pkg.tar.zst` as the second package in the same command.

Before upgrading from `0.6.5-1`, save your settings, wallpapers, SDDM configuration and administrative history. A full downgrade requires reinstalling the previous packages and restoring that backup. [Installation, upgrade and recovery](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/docs/releases/0.7.0/INSTALL.md)

The packages were built and checked in an isolated Arch Linux root. A CachyOS VM verified a real upgrade from `0.6.5-1` and graphical login through SDDM and PAM. A physical CachyOS host with Qt 6.12.0 verified the upgrade, administrative migration and login to Hyprland on Wayland. [Full changelog](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/CHANGELOG.md) · [Validation and known limits](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/docs/audits/STABILITY-SECURITY-PHASE-G2-2026-11-30.md)

## Downloads

- `sumi-sddm-0.7.0-1-any.pkg.tar.zst`
- `sumi-sddm-editor-0.7.0-1-any.pkg.tar.zst`
- `SHA256SUMS`
