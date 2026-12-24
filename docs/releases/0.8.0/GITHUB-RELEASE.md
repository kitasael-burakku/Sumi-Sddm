# Sumi SDDM 0.8.0

Login Edge comes alive: slow waves run around it, swell as you type, speed up while your password is checked and turn to the error color if it fails. You can change their size, speed, strength and color, or turn them off. Fields and buttons have a new plate style.

This version also works with [Ryoku](https://ryoku.dev). Sumi replaces only Ryoku's login theme, and `sumi-sddm system deactivate` brings it back. On Wayland greeters every screen has the login form, the background keeps its full color depth and the pointer is always visible.

- Nix build accounts no longer appear in the user list.
- A half-typed password is cleared after the idle time even if the mouse pointer rests on the screen.
- Login Edge shows your keyboard layouts when you have more than one.
- JSON API 1 is unchanged. There are six new settings.

## Install or upgrade

Verify the attached downloads with `sha256sum -c SHA256SUMS`. To install the theme and CLI, use `sudo pacman -U ./sumi-sddm-0.8.0-1-any.pkg.tar.zst`. If you use Sumi Settings, pass `./sumi-sddm-editor-0.8.0-1-any.pkg.tar.zst` as the second package in the same command. Upgrading from 0.7.x needs no extra steps. [Installation, upgrade and recovery](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/docs/releases/0.7.0/INSTALL.md)

[Full changelog](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/CHANGELOG.md)

## Downloads

- `sumi-sddm-0.8.0-1-any.pkg.tar.zst`
- `sumi-sddm-editor-0.8.0-1-any.pkg.tar.zst`
- `SHA256SUMS`
