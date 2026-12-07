# Sumi SDDM 0.7.2

Sumi SDDM 0.7.2 makes the greeter more reliable when screens come and go. The greeter now works out the primary screen itself, so with `multiMonitor=primary` the login form stays on the right screen even if the primary changes while the greeter is open. A screen can no longer keep taking the keyboard from another one, and each screen logs its state to help diagnose multi-monitor setups.

- Tested on a physical host with two monitors: screens turned off and back on in the greeter, including the primary one, with `multiMonitor=primary` and `multiMonitor=all`.
- JSON API 1, the settings schema and the administrative history are unchanged.

## Install or upgrade

Verify the attached downloads with `sha256sum -c SHA256SUMS`. To install the theme and CLI, use `sudo pacman -U ./sumi-sddm-0.7.2-1-any.pkg.tar.zst`. If you use Sumi Settings, pass `./sumi-sddm-editor-0.7.2-1-any.pkg.tar.zst` as the second package in the same command. Upgrading from 0.7.x needs no extra steps. [Installation, upgrade and recovery](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/docs/releases/0.7.0/INSTALL.md)

[Full changelog](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/CHANGELOG.md) · [Multi-monitor report](https://github.com/kitasael-burakku/Sumi-Sddm/blob/main/docs/audits/MULTIMONITOR-HW-2026-12-07.md)

## Downloads

- `sumi-sddm-0.7.2-1-any.pkg.tar.zst`
- `sumi-sddm-editor-0.7.2-1-any.pkg.tar.zst`
- `SHA256SUMS`
