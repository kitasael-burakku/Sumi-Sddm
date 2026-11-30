#!/usr/bin/env python3
"""Prueba el singleton de Sumi Shell con Quickshell offscreen y una CLI falsa, sin IPC real."""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FAKE = ROOT / "tests/py/fake_sumi_sddm.py"
SERVICE = ROOT / "integration/sumi-shell/services/SddmTheme.qml"

HARNESS = """
import QtQuick
import Quickshell
import "./services"

ShellRoot {
    id: root
    property bool started: false
    property int ms: 0
    Component.onCompleted: SddmTheme.claim("fixture", true)
    Timer {
        interval: 40
        running: true
        repeat: true
        onTriggered: {
            root.ms += interval
            const s = SddmTheme
            if (root.ms > 5000) {
                console.log("E2 " + JSON.stringify({ hang: true, status: s.status, busy: s.busy }))
                Qt.quit()
                return
            }
            if (!s.status || s.status === "checking" || s.busy || s.systemBusy) return
            if (ACTION && s.ready && !root.started) {
                root.started = true
                s.systemApply()
                s.reload()
                return
            }
            console.log("E2 " + JSON.stringify({
                status: s.status, detail: s.statusDetail, summary: s.infoText("sddmApplied"),
                caption: s.captionText("sddmApplied"), reason: s.reasonText("sddmApply"),
                notice: s.notice, error: s.error
            }))
            Qt.quit()
        }
    }
}
"""

CASES = {
    "missing": (None, False, {"status": "missing"}),
    "incompatible": ({"api": 2}, False, {"status": "incompatible"}),
    "broken": ({"garbage": True}, False, {"status": "broken"}),
    "exit127": ({"version_exit": 127}, False, {"status": "broken"}),
    "unavailable": ({"sys_status_error": True}, False, {"summary": "System state unknown"}),
    "legacy": ({}, False, {"summary": "Another theme selected in SDDM"}),
    "inSyncNull": ({"sys_status": {"inSync": None}}, False, {"caption": "Could not compare"}),
    "configError": ({"sys_status": {"inSync": None, "configError": {"message": "Invalid settings"}}},
                    True, {"caption": "Invalid settings", "reason": "Invalid settings"}),
    "otherManager": ({"active": True, "sys_status": {"displayManager": {"selected": "plasmalogin.service",
                     "sddmRunning": False}}}, False, {"summary": "plasmalogin.service"}),
    "pending": ({"active": True, "sys_status": {"greeterPending": True}}, False,
                {"summary": "Waiting for a new greeter"}),
    "cancelled": ({"deny": "cancelled"}, True, {"notice": "Authentication cancelled"}),
    "oldDenied": ({"deny": True, "old_cli": True}, True, {"notice": "Authorization was not completed"}),
    "notAuthorized": ({"deny": "notauth"}, True, {"notice": "Authorization was not completed"}),
    "noAgent": ({"deny": "noagent"}, True, {"error": "No polkit authentication agent"}),
    "unknown": ({"sys_fail": {"code": "timeout", "error": "x", "outcome": "unknown"}}, True,
                {"error": "The outcome is unknown"}),
    "incomplete": ({"sys_fail": {"code": "io", "error": "x", "incomplete": True}}, True,
                   {"error": "The operation is incomplete"}),
    "reverted": ({"sys_fail": {"code": "io", "error": "x", "reverted": True,
                               "recovered": {"action": "completed"}}}, True,
                 {"error": "previous state was restored", "notice": "earlier interrupted operation was completed"}),
    "queueTimeout": ({"delay": {"version": 2}}, False, {"status": "broken", "detail": "did not answer in time"}),
    "privilegedTimeout": ({"delay": {"apply": 2}}, True, {"error": "The outcome is unknown"}),
}


def run(qs: str, service: str, case: str) -> tuple[bool, str]:
    fixture, action, expected = CASES[case]
    with tempfile.TemporaryDirectory(prefix="e2qs-", dir="/tmp") as tmp:
        root = Path(tmp)
        for name in ("services", "home", "bin", "runtime"):
            (root / name).mkdir(mode=0o700)
        home = root / "home"
        if fixture is not None:
            exe = root / "bin/sumi-sddm"
            exe.write_text(f"#!{sys.executable} -IB\n" + FAKE.read_text())
            exe.chmod(0o755)
            exe.with_name("state.json").write_text(json.dumps(fixture))
        (root / "services/SddmTheme.qml").write_text(service)
        (root / "services/qmldir").write_text("singleton SddmTheme 1.0 SddmTheme.qml\n")
        (root / "services/Clock.qml").write_text('pragma Singleton\nimport QtQuick\nQtObject { function fmt(t) { return "" } }\n')
        with (root / "services/qmldir").open("a") as f:
            f.write("singleton Clock 1.0 Clock.qml\n")
        (root / "shell.qml").write_text(HARNESS.replace("ACTION", str(action).lower()))
        env = {"HOME": str(home), "PATH": str(root / "bin"), "LANG": "C.UTF-8",
               "XDG_CONFIG_HOME": str(home / "config"), "XDG_CACHE_HOME": str(home / "cache"),
               "XDG_STATE_HOME": str(home / "state"), "XDG_DATA_HOME": str(home / "data"),
               "XDG_RUNTIME_DIR": str(root / "runtime"), "QT_QPA_PLATFORM": "offscreen",
               "DBUS_SESSION_BUS_ADDRESS": "disabled:", "DBUS_SYSTEM_BUS_ADDRESS": "disabled:",
               "QS_NO_RELOAD_POPUP": "1", "QT_FORCE_STDERR_LOGGING": "1", "NO_COLOR": "1"}
        result = subprocess.run([qs, "-p", str(root)], env=env, capture_output=True, text=True, timeout=12)
        log = result.stdout + result.stderr
        reports = [line.split("E2 ", 1)[1] for line in log.splitlines() if "E2 {" in line]
        if result.returncode or not reports:
            return False, log[-3000:]
        doc = json.loads(reports[-1])
        calls = root / "bin/log.jsonl"
        if case == "configError" and calls.exists() and any(
                json.loads(line)[:2] == ["system", "apply"] for line in calls.read_text().splitlines()):
            return False, "Apply ran despite configError"
        return all(value in str(doc.get(key, "")) for key, value in expected.items()), repr(doc)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--service", type=Path, default=SERVICE)
    parser.add_argument("--case", choices=CASES, action="append")
    args = parser.parse_args()
    qs = shutil.which("qs")
    if not qs:
        parser.error("qs absent")
    service = args.service.read_text().replace("commandTimeout: 75000", "commandTimeout: 300")
    service = service.replace("systemTimeout: 1530000", "systemTimeout: 300")
    failed = False
    for case in args.case or CASES:
        ok, detail = run(qs, service, case)
        print(f"{'PASS' if ok else 'FAIL'} {case}" + (f" · {detail}" if not ok else ""), flush=True)
        failed |= not ok
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
