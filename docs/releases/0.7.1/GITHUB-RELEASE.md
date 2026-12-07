# Sumi SDDM 0.7.1

Sumi SDDM 0.7.1 makes the greeter easier to use with several monitors. With `multiMonitor=all`, the keyboard follows the mouse: move the pointer to another screen and type there, with no click needed. A resting pointer leaves the keyboard where it is, and with `multiMonitor=primary` the other screens never take it.

- The changelog explains how to match the X11 greeter's screen order, primary screen and refresh rates to your desktop, and what to do if animations feel heavy with monitors at different refresh rates.
- JSON API 1, the settings schema and the administrative history are unchanged.

## Install or upgrade

Verify the attached downloads with `sha256sum -c SHA256SUMS`. To install the theme and CLI, use `sudo pacman -U ./sumi-sddm-0.7.1-1-any.pkg.tar.zst`. If you use Sumi Settings, pass `./sumi-sddm-editor-0.7.1-1-any.pkg.tar.zst` as the second package in the same command. Upgrading from 0.7.0 needs no extra steps. [Installation, upgrade and recovery](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/docs/releases/0.7.0/INSTALL.md)

Validated on a physical CachyOS host with two monitors at 200 Hz and 75 Hz and an X11 greeter. [Full changelog](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/CHANGELOG.md) · [Multi-monitor report](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/docs/audits/MULTIMONITOR-HW-2026-12-07.md)

## Downloads

- `sumi-sddm-0.7.1-1-any.pkg.tar.zst`
- `sumi-sddm-editor-0.7.1-1-any.pkg.tar.zst`
- `SHA256SUMS`
