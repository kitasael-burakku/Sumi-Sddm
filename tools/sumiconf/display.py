"""Estado de systemd y evidencia del greeter, mediante consultas de sólo lectura."""
from __future__ import annotations

import os
import pwd
import subprocess
import time
from pathlib import Path

from .greeterlog import config_time

SDDM = "sddm.service"
THEME = Path("/usr/share/sddm/themes/sumi")


def query(argv: list[str]) -> str:
    try:
        result = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=3,
                                env={**os.environ, "LC_ALL": "C"})
    except (OSError, subprocess.TimeoutExpired):
        return ""
    # systemctl también devuelve propiedades para una unidad not-found, con salida distinta de cero.
    return result.stdout


def state() -> tuple[dict, int]:
    """(estado público, PID principal para identificar los greeters de SDDM)."""
    output = query(["/usr/bin/systemctl", "--system", "--no-pager", "show",
                    "-p", "Id,LoadState,UnitFileState,ActiveState,MainPID", SDDM, "display-manager.service"])
    blocks = [dict(line.split("=", 1) for line in block.splitlines() if "=" in line)
              for block in output.strip().split("\n\n")]
    sddm, alias = blocks if len(blocks) == 2 else ({}, {})
    if sddm.get("Id") != SDDM:
        sddm = {}
    selected = alias.get("Id") if alias.get("LoadState") == "loaded" else None
    if alias.get("LoadState") in ("not-found", "masked"):
        selected = ""

    enabled = sddm.get("UnitFileState")
    pid = sddm.get("MainPID", "")
    main_pid = int(pid) if pid.isdecimal() else 0
    active = sddm.get("ActiveState")
    running = None
    if active in ("active", "reloading", "refreshing") and main_pid:
        running = True
    elif active in ("inactive", "failed", "maintenance"):
        running = False

    return {"selected": selected, "sddmInstalled": Path("/usr/bin/sddm").is_file(),
            "sddmEnabled": enabled in ("enabled", "enabled-runtime") if enabled else
            False if sddm.get("LoadState") == "not-found" else None,
            "sddmRunning": running}, main_pid


def descendant(pid: int, ancestor: int, parents: dict[int, int]) -> bool:
    seen = set()
    while pid in parents and pid not in seen:
        seen.add(pid)
        pid = parents[pid]
        if pid == ancestor:
            return True
    return False


def greeter_pending(main_pid: int) -> bool | None:
    """Compara el tema del argv y los archivos aplicados con greeters vivos de ese daemon."""
    try:
        uid = pwd.getpwnam("sddm").pw_uid
    except KeyError:
        return None
    before = time.time()
    output = query(["/usr/bin/ps", "-e", "-o", "pid=,ppid=,uid=,etimes=,comm="])
    after = time.time()
    parents, greeters = {}, []
    for line in output.splitlines():
        fields = line.split(maxsplit=4)
        if len(fields) != 5 or not all(word.isdecimal() for word in fields[:4]):
            continue
        pid, ppid, owner, elapsed = map(int, fields[:4])
        parents[pid] = ppid
        # Linux limita comm a 15 bytes. Para distinguir Qt 6 y el tema, se lee argv debajo.
        if owner == uid and fields[4] == "sddm-greeter-qt":
            greeters.append((pid, elapsed))

    changed_at = config_time(THEME)
    results = []
    for pid, elapsed in greeters:
        if not descendant(pid, main_pid, parents):
            continue
        try:
            argv = Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
            if Path(os.fsdecode(argv[0])).name != "sddm-greeter-qt6":
                continue
            theme = argv[argv.index(b"--theme") + 1] if b"--theme" in argv else b""
        except (OSError, IndexError):
            results.append(None)
            continue
        theme_path = Path(os.fsdecode(theme))
        same_theme = theme_path == THEME
        if not same_theme and theme:
            if not theme_path.is_absolute():
                results.append(None)
                continue
            try:
                same_theme = theme_path.samefile(THEME)
            except FileNotFoundError:
                pass
            except OSError:
                results.append(None)
                continue
        if not same_theme:
            results.append(True)
        elif changed_at is None:
            results.append(None)
        elif changed_at > after - elapsed:
            results.append(True)
        elif changed_at <= before - elapsed - 1:
            results.append(False)
        else:
            results.append(None)
    if any(result is True for result in results):
        return True
    if results and all(result is False for result in results):
        return False
    return None


def effective(manager: dict) -> bool | None:
    """¿Coinciden la selección del gestor y el servicio SDDM en ejecución?"""
    selected = manager.get("selected")
    running = manager.get("sddmRunning")
    if (selected is not None and selected != SDDM) or running is False:
        return False
    return True if selected == SDDM and running is True else None
