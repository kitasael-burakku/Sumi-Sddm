"""La música de la ventana (audio.py) con un `cava` falso: cuándo corre, qué niveles da y que no deja procesos.

Y el shader: que liquid.frag.qsb sea el de liquid.frag. Se salta sin PySide6.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
EDITOR = ROOT / "editor" / "sumi_sddm_editor"
sys.path.insert(0, str(ROOT / "editor"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from qt_support import QGuiApplication, app, flush_deletes, spin, wait  # noqa: E402

if QGuiApplication is not None:
    from PySide6.QtCore import QSettings, QUrl
    from PySide6.QtGui import QWindow
    from PySide6.QtQml import QQmlApplicationEngine
    from sumi_sddm_editor.audio import BANDS, RETRIES, AudioFeed, parse
    from sumi_sddm_editor.backend import Backend

FAKE = """#!{python} -IB
import os, sys, time
d = {dir!r}
open(d + "/starts", "a").write(str(os.getpid()) + "\\n")
open(d + "/config", "w").write(open(sys.argv[sys.argv.index("-p") + 1]).read())
if os.path.exists(d + "/fail"): sys.exit(1)
while True:
    value = open(d + "/value").read() if os.path.exists(d + "/value") else "500"
    print(";".join([value] * {bands}) + ";", flush=True)
    time.sleep(0.02)
"""


@unittest.skipIf(QGuiApplication is None, "PySide6 no está instalado")
class AudioFeedTest(unittest.TestCase):
    def setUp(self):
        app()
        self._tmp = tempfile.TemporaryDirectory(prefix="sumi-audio-")
        self.dir = Path(self._tmp.name)
        self.cava = self.dir / "cava"
        self.cava.write_text(FAKE.format(python=sys.executable, dir=str(self.dir), bands=BANDS))
        self.cava.chmod(0o755)
        self.window = QWindow()
        self.window.resize(100, 100)
        self.window.show()
        self.assertTrue(wait(self.window.isExposed, 3))
        self.feeds = []

    def tearDown(self):
        for feed in self.feeds:
            feed.shutdown()
            feed.deleteLater()
        self.window.destroy()
        flush_deletes()
        for pid in self.starts():
            self.assertFalse(os.path.exists(f"/proc/{pid}"), "ningún cava queda vivo")
        self._tmp.cleanup()

    def feed(self, **kw) -> AudioFeed:
        kw.setdefault("program", str(self.cava))
        kw.setdefault("retry_ms", 20)
        feed = AudioFeed(settings=QSettings(str(self.dir / "editor.conf"), QSettings.Format.IniFormat), **kw)
        self.feeds.append(feed)
        feed.watch(self.window)
        return feed

    def starts(self) -> list[str]:
        path = self.dir / "starts"
        return path.read_text().split() if path.exists() else []

    def test_parse(self):
        self.assertEqual(parse(b"0;500;1000;" + b"0;" * (BANDS - 3)), [0.0, 0.5, 1.0] + [0.0] * (BANDS - 3))
        for bad in (b"", b"1;2;3;", b"x;" * BANDS):
            self.assertIsNone(parse(bad), bad)

    def test_levels_follow_the_music_and_silence_is_empty(self):
        feed = self.feed()
        feed.wanted = True
        self.assertTrue(wait(lambda: feed.levels == [0.5] * BANDS, 5))
        self.assertNotIn("source", (self.dir / "config").read_text(), "la salida de audio, lo que cava elige solo")
        (self.dir / "value").write_text("0")
        self.assertTrue(wait(lambda: feed.levels == [], 5))

    def test_runs_only_while_it_can_be_seen(self):
        feed = self.feed()
        self.assertFalse(feed.running, "nadie lo ha pedido")
        feed.wanted = True
        self.assertTrue(wait(lambda: feed.levels, 5))
        self.window.hide()
        self.assertTrue(wait(lambda: not feed.running, 3))
        self.assertEqual(feed.levels, [])
        self.window.show()
        self.assertTrue(wait(lambda: feed.levels, 5))
        feed.wanted = False
        self.assertFalse(feed.running)

    def test_the_choice_is_remembered(self):
        feed = self.feed()
        feed.wanted = True
        self.assertTrue(feed.enabled)
        feed.enabled = False
        self.assertFalse(feed.running)
        feed._settings.sync()
        again = self.feed()
        again.wanted = True
        self.assertFalse(again.enabled)
        self.assertFalse(again.running)

    def test_gives_up_quietly(self):
        (self.dir / "fail").touch()
        feed = self.feed()
        feed.wanted = True
        self.assertTrue(wait(lambda: len(self.starts()) == RETRIES + 1, 5))
        spin(0.2)
        self.assertEqual(len(self.starts()), RETRIES + 1)
        self.assertFalse(feed.running)

    def test_without_cava(self):
        feed = self.feed(program="")
        feed.wanted = True
        self.assertFalse(feed.available)
        self.assertFalse(feed.running)

    def test_window_takes_the_feed(self):
        """La ventana real con la música puesta: carga sin avisos y, sin shaders (software), no la pide."""
        backend, feed, engine = Backend(program=str(self.dir / "none")), self.feed(), QQmlApplicationEngine()
        warnings = []
        engine.warnings.connect(lambda found: warnings.extend(w.toString() for w in found))
        engine.setInitialProperties({"backend": backend, "music": feed})
        engine.load(QUrl.fromLocalFile(str(EDITOR / "Main.qml")))
        self.assertTrue(engine.rootObjects(), warnings)
        spin(0.2)
        self.assertFalse(feed.wanted)
        self.assertEqual(warnings, [])
        backend.shutdown()
        engine.deleteLater()
        flush_deletes()
        backend.deleteLater()


class ShaderTest(unittest.TestCase):
    QSB = "/usr/lib/qt6/bin/qsb"

    def test_compiled_shader_matches_its_source(self):
        if not os.access(self.QSB, os.X_OK):
            self.skipTest("sin qsb (qt6-shadertools)")

        def dump(path) -> str:
            return subprocess.run([self.QSB, "-d", str(path)], check=True, capture_output=True, text=True).stdout

        with tempfile.TemporaryDirectory(prefix="sumi-qsb-") as tmp:
            fresh = Path(tmp) / "liquid.qsb"
            subprocess.run([self.QSB, "--glsl", "100 es,120,150", "-o", str(fresh), str(EDITOR / "liquid.frag")],
                           check=True, capture_output=True)
            self.assertEqual(dump(EDITOR / "liquid.frag.qsb"), dump(fresh), "recompílalo (orden en liquid.frag)")


if __name__ == "__main__":
    unittest.main()
