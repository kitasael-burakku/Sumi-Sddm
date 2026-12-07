"""La pantalla principal se decide en vivo, no con el `primaryScreen` que SDDM fija al crear cada vista.

SDDM 0.21 asigna `primaryScreen` una sola vez (GreeterApp::addViewForScreen) y no lo actualiza. Con
multiMonitor=primary, apagar y volver a encender la salida principal en el X del greeter dejó dos vistas con
formulario que se quitaban el teclado a cada tecla (2026-12-07). Aquí se reproduce el valor desfasado: las dos
vistas reciben el mismo `primaryScreen` y sólo la de la primera pantalla de Qt (la principal) debe serlo.

Necesita su propio proceso: la plataforma offscreen con dos pantallas se configura antes de crear la aplicación.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]

CHILD = r"""
import json, sys
from PySide6.QtCore import QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView

app = QGuiApplication([])
screens = app.screens()
stale = sys.argv[2] == "true"
views, result = [], []
for screen in screens:
    view = QQuickView()
    view.setScreen(screen)
    view.setGeometry(screen.geometry())  # como SDDM: si no, Qt la deja en la pantalla de (0,0)
    view.rootContext().setContextProperty("primaryScreen", stale)  # desfasado a propósito, igual en las dos
    view.rootContext().setContextProperty("config", {"animations": "false", "multiMonitor": "primary"})
    view.setSource(QUrl.fromLocalFile(sys.argv[1]))
    assert view.status() == QQuickView.Status.Ready, view.errors()
    view.show()
    views.append(view)
for _ in range(20):
    app.processEvents()
for view in views:
    greeter = view.rootObject().childItems()[0]
    result.append({"screen": view.screen().name(), "primary": greeter.property("primary"),
                   "form": greeter.property("loginUi")})
print(json.dumps({"qtPrimary": app.primaryScreen().name(), "views": result}))
"""


def run(stale: bool) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        cfg = Path(tmp) / "screens.json"
        cfg.write_text(json.dumps({"synthesizeToplevelWindows": True, "windowFrameMargins": False, "screens": [
            {"name": "OFF-1", "x": 0, "y": 0, "width": 1280, "height": 800, "logicalDpi": 96, "logicalBaseDpi": 96,
             "dpr": 1},
            {"name": "OFF-2", "x": 1280, "y": 0, "width": 1280, "height": 800, "logicalDpi": 96,
             "logicalBaseDpi": 96, "dpr": 1},
        ]}))
        env = dict(os.environ, QT_QPA_PLATFORM=f"offscreen:configfile={cfg}", QT_QUICK_BACKEND="software")
        env.pop("QT_QPA_PLATFORMTHEME", None)
        p = subprocess.run([sys.executable, "-I", "-c", CHILD, str(ROOT / "theme" / "sumi" / "Main.qml"),
                            "true" if stale else "false"], env=env, capture_output=True, text=True, timeout=60)
        if p.returncode != 0:
            raise AssertionError(p.stderr[-2000:])
        return json.loads(p.stdout.strip().splitlines()[-1])


try:
    import PySide6  # noqa: F401
    HAVE_PYSIDE = True
except ImportError:          # pragma: no cover - depende del sistema
    HAVE_PYSIDE = False


@unittest.skipUnless(HAVE_PYSIDE, "PySide6 no está instalado")
class LivePrimary(unittest.TestCase):
    def check(self, stale: bool):
        out = run(stale)
        views = {v["screen"]: v for v in out["views"]}
        self.assertEqual(len(views), 2, out)
        self.assertEqual([s for s, v in views.items() if v["primary"]], [out["qtPrimary"]], out)
        self.assertEqual([s for s, v in views.items() if v["form"]], [out["qtPrimary"]],
                         "con multiMonitor=primary, sólo la principal tiene formulario")

    def test_both_views_told_they_are_primary(self):
        self.check(stale=True)

    def test_no_view_told_it_is_primary(self):
        self.check(stale=False)


if __name__ == "__main__":
    unittest.main()
