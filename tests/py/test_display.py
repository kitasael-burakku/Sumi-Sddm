from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from sumiconf import display


def unit(name, load="loaded", enabled="", active="inactive", pid=0):
    return f"Id={name}\nLoadState={load}\nUnitFileState={enabled}\nActiveState={active}\nMainPID={pid}\n"


class DisplayManagerTest(unittest.TestCase):
    def test_selection_enablement_and_execution_are_independent(self):
        for name, enabled, active, pid, expected in (
            ("sddm.service", "enabled", "active", 42, ("sddm.service", True, True, True)),
            ("plasmalogin.service", "disabled", "inactive", 0, ("plasmalogin.service", False, False, False)),
            ("gdm.service", "disabled", "active", 42, ("gdm.service", False, True, False)),
            ("display-manager.service", "enabled", "inactive", 0, ("", True, False, False)),
            ("sddm.service", "enabled", "activating", 0, ("sddm.service", True, None, None)),
        ):
            with self.subTest(name=name, active=active):
                alias = unit(name, load="not-found" if name == "display-manager.service" else "loaded")
                with patch.object(display, "query", return_value=unit(display.SDDM, enabled=enabled,
                                                                     active=active, pid=pid) + "\n" + alias):
                    status, main = display.state()
                self.assertEqual((status["selected"], status["sddmEnabled"], status["sddmRunning"],
                                  display.effective(status)), expected)
                self.assertEqual(main, pid)

    def test_manager_unavailable_is_unknown_even_with_sddm_installed(self):
        with patch.object(display.subprocess, "run", side_effect=subprocess.TimeoutExpired("systemctl", 3)), \
                patch.object(Path, "is_file", return_value=True):
            status, pid = display.state()
        self.assertEqual(status, {"selected": None, "sddmEnabled": None, "sddmRunning": None,
                                  "sddmInstalled": True})
        self.assertIsNone(display.effective(status))
        self.assertEqual(pid, 0)

    def test_greeter_uses_only_live_sddm_descendants_and_compares_mtime(self):
        ps = ("42 1 0 60 sddm\n"
              "43 42 0 55 sddm-helper\n"
              "44 43 956 50 sddm-greeter-qt\n"
              "99 1 956 10 sddm-greeter-qt\n")
        for mtime, theme, expected in (
            (980, "/usr/share/sddm/themes/sumi", True),
            (900, "/usr/share/sddm/themes/sumi", False),
            (950, "/usr/share/sddm/themes/sumi", None),
            (900, "/usr/share/sddm/themes/breeze", True),
        ):
            with self.subTest(mtime=mtime, theme=theme), patch.object(display, "query", return_value=ps), \
                    patch.object(display.pwd, "getpwnam", return_value=SimpleNamespace(pw_uid=956)), \
                    patch.object(display, "config_time", return_value=mtime), \
                    patch.object(display.time, "time", return_value=1000), \
                    patch.object(Path, "read_bytes",
                                 return_value=b"/usr/bin/sddm-greeter-qt6\0--theme\0" + theme.encode() + b"\0") as cmd:
                self.assertIs(display.greeter_pending(42), expected)
                self.assertEqual(cmd.call_count, 1)

    def test_greeter_unobservable_is_unknown(self):
        with patch.object(display, "query", return_value=""), \
                patch.object(display.pwd, "getpwnam", return_value=SimpleNamespace(pw_uid=956)):
            self.assertIsNone(display.greeter_pending(42))
