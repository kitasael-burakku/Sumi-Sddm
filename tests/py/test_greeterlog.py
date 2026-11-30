"""`system log`: resumen del journal del greeter (registros sintéticos; no lee el journal real)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "tools"))
from sumiconf import greeterlog  # noqa: E402

THEME = "Loading file:///usr/share/sddm/themes/sumi/Main.qml..."
READY = "sumi-sddm: ready users=1 sessions=2 primary=true clock=24h custom=7"


def g(msg, pid="884", uid="960", t=100):
    return {"id": "sddm-greeter-qt6", "pid": pid, "uid": uid, "message": msg, "time": t}


def d(msg, t=100, uid="0"):
    return {"id": "sddm", "pid": "821", "uid": uid, "message": msg, "time": t}


class GreeterLogTest(unittest.TestCase):
    def test_clean_login(self):
        s = greeterlog.summarize([g(THEME), g(READY), d("Message received from greeter: Connect"),
                                  d("Message received from greeter: Login"),
                                  d('Session "/usr/share/wayland-sessions/hyprland.desktop" selected, command: "x"'),
                                  g("Message received from daemon: LoginSucceeded")], 7, uid="960", config_time=50)
        self.assertTrue(s["sumiOk"])
        self.assertEqual(s["logins"], {"succeeded": 1, "failed": 0})
        self.assertEqual(s["sessions"], ["hyprland.desktop"])

    def test_failed_then_ok_and_reboot_request(self):
        # Como lo registra SDDM 0.21 (visto en la prueba B1): LoginFailed dos veces por intento y usuario vacío.
        s = greeterlog.summarize([g(THEME), g(READY), d("Message received from greeter: Login"),
                                  d('Authentication error: SDDM::Auth::ERROR_AUTHENTICATION "Authentication failure"'),
                                  d('Authentication for user  ""  failed'),
                                  g('Information Message received from daemon:  "Authentication failure"'),
                                  g("Message received from daemon: LoginFailed"),
                                  g("Message received from daemon: LoginFailed"),
                                  d("Message received from greeter: Login"),
                                  d('Authentication for user  "someone"  successful'),
                                  g("Message received from daemon: LoginSucceeded"),
                                  d("Message received from greeter: Reboot")], 7, uid="960")
        self.assertEqual(s["logins"], {"succeeded": 1, "failed": 1})
        self.assertEqual(s["informationMessages"], 1)
        self.assertEqual(s["requests"], {"Login": 2, "Reboot": 1})

    def test_qml_warning_and_wrong_custom_are_problems(self):
        s = greeterlog.summarize([g(THEME), g(READY.replace("custom=7", "custom=3")),
                                  g("file:///usr/share/sddm/themes/sumi/components/Greeter.qml:10: TypeError: x")],
                                 7, uid="960", config_time=50)
        self.assertFalse(s["sumiOk"])
        probs = s["greeters"][0]["problems"]
        self.assertTrue(any("TypeError" in p for p in probs) and any("custom=7" in p for p in probs))

    def test_test_mode_windows_and_other_themes_do_not_count(self):
        s = greeterlog.summarize([g(THEME, pid="5", uid="1000"), g(READY.replace("custom=7", "custom=1"), pid="5",
                                                                     uid="1000"),
                                  g("Loading file:///usr/share/sddm/themes/orbital/Main.qml...", pid="9")],
                                 7, uid="960")
        self.assertEqual([x["sumi"] for x in s["greeters"]], [False])
        self.assertFalse(s["sumiOk"], "sin un Sumi real no hay nada que dar por bueno")

    # ── Bloque 1.3 (H3): la configuración de hoy sólo se compara con greeters que arrancaron después de aplicarla ──
    def test_config_applied_before_the_greeter_is_compared(self):
        s = greeterlog.summarize([g(THEME, t=100), g(READY.replace("custom=7", "custom=3"), t=100)], 7, uid="960",
                                 config_time=90.5)
        run = s["greeters"][0]
        self.assertEqual((run["config"], run["customChecked"], run["ok"]), ("same", True, False))
        self.assertTrue(any("custom=7" in p for p in run["problems"]))

    def test_config_applied_after_the_greeter_is_not_a_problem(self):
        s = greeterlog.summarize([g(THEME, t=100), g(READY.replace("custom=7", "custom=3"), t=100)], 7, uid="960",
                                 config_time=160.0)
        run = s["greeters"][0]
        self.assertEqual((run["config"], run["customChecked"], run["ok"]), ("changedAfter", False, True))
        self.assertTrue(s["sumiOk"])

    def test_unknown_times_are_not_compared_but_said(self):
        for kw, t in (({"config_time": None}, 100), ({"config_time": 50.0}, 0)):
            with self.subTest(kw=kw, t=t):
                s = greeterlog.summarize([g(THEME, t=t), g(READY.replace("custom=7", "custom=3"), t=t)], 7,
                                         uid="960", **kw)
                run = s["greeters"][0]
                self.assertEqual((run["config"], run["customChecked"], run["ok"]), ("unknown", False, True))

    def test_real_problems_are_still_problems_after_a_later_change(self):
        s = greeterlog.summarize([g(THEME, t=100), g(READY, t=100),
                                  g("file:///usr/share/sddm/themes/sumi/components/Greeter.qml:10: TypeError: x", t=100),
                                  g("file:///usr/share/sddm/themes/sumi/components/Background.qml:107:5: QML Image: "
                                    "Cannot open: file:///usr/share/x.png", t=100)], 7, uid="960", config_time=160.0)
        self.assertFalse(s["sumiOk"])
        probs = s["greeters"][0]["problems"]
        self.assertTrue(any("TypeError" in p for p in probs) and any("Cannot open" in p for p in probs))
        s = greeterlog.summarize([g("Loading file:///usr/share/sddm/themes/sumi/Main.qml...", t=100)], 7, uid="960",
                                 config_time=160.0)
        self.assertFalse(s["sumiOk"], "sin «ready» sigue siendo un problema")

    def test_config_time_reads_the_theme_directory(self):
        import os
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            os.utime(d, (1000, 1000))
            self.assertEqual(greeterlog.config_time(d), 1000)
            conf = os.path.join(d, "theme.conf.user")
            open(conf, "w").close()
            os.utime(conf, (2000, 2000))
            os.utime(d, (1000, 1000))                 # crearlo movió el del directorio: se fija de nuevo
            self.assertEqual(greeterlog.config_time(d), 2000)
        self.assertIsNone(greeterlog.config_time("/nonexistent/sumi"))

    # ── Fase D (M3) ──
    def test_unloadable_avatar_is_a_warning_not_a_problem(self):
        avatar = ("file:///usr/share/sddm/themes/sumi/components/Avatar.qml:66:5: QML Image: Cannot open: "
                  "file:///home/someone/.face.icon")
        s = greeterlog.summarize([g(THEME), g(avatar), g(READY)], 7, uid="960", config_time=50)
        run = s["greeters"][0]
        self.assertTrue(s["sumiOk"])
        self.assertEqual((run["problems"], run["avatarWarnings"]), ([], 1))
        self.assertNotIn("someone", repr(s))
        s = greeterlog.summarize([g(THEME), g(avatar), g(READY),
                                  g("file:///usr/share/sddm/themes/sumi/components/Greeter.qml:10: TypeError: x")],
                                 7, uid="960", config_time=50)
        self.assertFalse(s["sumiOk"])

    def test_no_usernames_in_summary(self):
        s = greeterlog.summarize([g(THEME), g(READY), d('Authentication for user  "kitasa"  successful')], 7, uid="960")
        self.assertNotIn("kitasa", repr(s))

    def test_daemon_entries_require_trusted_uid(self):
        s = greeterlog.summarize([g(THEME), g(READY), d("Message received from greeter: Login"),
                                  d("Message received from greeter: Reboot", uid="1000"),
                                  d('Session "external.desktop" selected', uid="1000"),
                                  d('Authentication for user "someone" successful', uid="1000")], 7, uid="960")
        self.assertEqual(s["requests"], {"Login": 1})
        self.assertEqual(s["sessions"], [])
        self.assertEqual(s["logins"], {"succeeded": 0, "failed": 0})


if __name__ == "__main__":
    unittest.main()
