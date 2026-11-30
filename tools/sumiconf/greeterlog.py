"""`sumi-sddm system log`: qué pasó en la pantalla de inicio de un arranque, leído del journal (sin root).

Se juzga cada greeter que cargó Sumi con la misma regla que la prueba previa del helper (`probe.judge`: el tema llega
a `sumi-sddm: ready`, con el `custom` esperado y sin avisos QML). El `custom` esperado sale de la configuración
aplicada AHORA: sólo se compara con greeters que arrancaron después de que se aplicara (bloque 1.3, H3); con uno
anterior, o sin una hora fiable, se informa y no se compara. Los avisos QML, los fallos de carga y la falta de
`ready` se juzgan siempre y se resume lo que pidió el greeter al daemon
(Login, Reboot, PowerOff…) y cómo respondió (LoginSucceeded / LoginFailed). No sale ningún nombre de usuario,
contraseña ni valor de configuración: sólo recuentos, la sesión elegida y los avisos del tema.
"""
from __future__ import annotations

import json
import pwd
import re
import subprocess
from collections import Counter

from . import probe
from .schema import ConfigError

GREETER_ID = "sddm-greeter-qt6"
DAEMON_ID = "sddm"
THEME_RE = re.compile(r"Loading (file://\S+/)Main\.qml")
FROM_GREETER_RE = re.compile(r"Message received from greeter: (\w+)")
FROM_DAEMON_RE = re.compile(r"Message received from daemon: (\w+)")
SESSION_RE = re.compile(r'Session "([^"]+)" selected')
# Una línea del daemon por intento. (El greeter recibe LoginFailed DOS veces por intento fallido en SDDM 0.21, y
# en un fallo el helper de SDDM informa de un usuario vacío: no se cuenta por el greeter ni se guarda el nombre.)
AUTH_RE = re.compile(r"Authentication for user .* (successful|failed)\s*$")
INFO = "Information Message received from daemon"


def read_journal(boot: int) -> list[dict]:
    """Entradas del greeter y del daemon de ese arranque (0 = el actual, -1 = el anterior…)."""
    try:
        p = subprocess.run(["journalctl", "-b", str(boot), "-o", "json", "--no-pager",
                            f"SYSLOG_IDENTIFIER={GREETER_ID}", "+", f"SYSLOG_IDENTIFIER={DAEMON_ID}"],
                           capture_output=True, text=True, timeout=60)
    except subprocess.TimeoutExpired:
        raise ConfigError("journalctl no respondió a tiempo", en="journalctl did not answer in time",
                          code="timeout") from None
    out = []
    for line in p.stdout.splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        msg = d.get("MESSAGE", "")
        if isinstance(msg, list):
            msg = bytes(msg).decode("utf-8", "replace")
        out.append({"id": d.get("SYSLOG_IDENTIFIER", ""), "pid": str(d.get("_PID", "")), "message": str(msg),
                    "uid": str(d.get("_UID", "")), "time": int(d.get("__REALTIME_TIMESTAMP", "0")) // 1_000_000})
    return out


def greeter_uid() -> str:
    try:
        return str(pwd.getpwnam("sddm").pw_uid)
    except KeyError:
        return ""


def config_time(theme_dir) -> float | None:
    """Cuándo cambió por última vez lo aplicado en el tema (sin privilegios): el mtime más reciente del directorio
    del tema, de backgrounds/ y de theme.conf.user. El helper escribe con rename, así que crear, cambiar o quitar la
    configuración mueve el del directorio. None si no se puede saber."""
    import os
    times = []
    for p in (theme_dir, os.path.join(theme_dir, "backgrounds"), os.path.join(theme_dir, "theme.conf.user")):
        try:
            times.append(os.stat(p).st_mtime)
        except OSError:
            continue
    return max(times) if times else None


def summarize(entries: list[dict], expect_custom: int | None, theme_name: str = "sumi",
              uid: str | None = None, config_time: float | None = None) -> dict:
    """Sólo cuentan los greeters del usuario `sddm` (los de verdad): las ventanas `--test-mode` corren como el
    usuario, sobre copias con otra configuración.

    `config_time`: cuándo se aplicó la configuración de la que sale `expect_custom` (None = no se sabe). El `custom`
    sólo se compara con greeters que arrancaron después."""
    uid = greeter_uid() if uid is None else uid
    greeters: dict[str, list[str]] = {}
    times: dict[str, int] = {}
    requests: Counter = Counter()
    replies: Counter = Counter()
    sessions: list[str] = []
    auth: Counter = Counter()
    for e in entries:
        m = e["message"]
        if e["id"] == GREETER_ID:
            if not uid or e.get("uid") != uid:
                continue
            greeters.setdefault(e["pid"], []).append(m)
            times.setdefault(e["pid"], e["time"])
            r = FROM_DAEMON_RE.search(m)
            if r:
                replies[r.group(1)] += 1
            if INFO in m:
                replies["InformationMessage"] += 1
        elif e["id"] == DAEMON_ID and e.get("uid") == "0":
            r = FROM_GREETER_RE.search(m)
            if r:
                requests[r.group(1)] += 1
            s = SESSION_RE.search(m)
            if s:
                sessions.append(s.group(1).rsplit("/", 1)[-1])
            a = AUTH_RE.search(m)
            if a:
                auth[a.group(1)] += 1
    runs = []
    for pid, lines in greeters.items():
        theme = next((t.group(1) for l in lines for t in [THEME_RE.search(l)] if t), "")
        if not theme.rstrip("/").endswith("/" + theme_name):
            runs.append({"pid": pid, "time": times[pid], "theme": theme, "sumi": False})
            continue
        started = times[pid]
        if expect_custom is None:
            check, config = None, "none"
        elif config_time is None or not started:
            check, config = None, "unknown"          # sin hora fiable: no se compara (ni se da por bueno el custom)
        elif config_time > started:
            check, config = None, "changedAfter"     # se aplicó otra configuración después de este arranque
        else:
            check, config = expect_custom, "same"
        ok, problems, ready = probe.judge(lines, theme, check)
        runs.append({"pid": pid, "time": started, "theme": theme, "sumi": True, "ok": ok,
                     "ready": ready.strip(), "problems": problems[:10], "customChecked": check is not None,
                     "config": config, "avatarWarnings": probe.avatar_warnings(lines, theme)})
    sumi = [r for r in runs if r["sumi"]]
    return {"greeters": runs, "sumiOk": bool(sumi) and all(r["ok"] for r in sumi),
            "requests": dict(requests),
            "logins": {"succeeded": auth.get("successful", replies.get("LoginSucceeded", 0)),
                       "failed": auth.get("failed", 0) if auth else replies.get("LoginFailed", 0)},
            "informationMessages": replies.get("InformationMessage", 0), "sessions": sessions,
            "expectCustom": expect_custom, "configTime": config_time}
