"""Dos pantallas como en SDDM (una vista y un motor QML por pantalla): el teclado sigue al puntero.

Con dos monitores reales en X11 (sin gestor de ventanas), mover el ratón a la otra pantalla no le daba el teclado:
había que pulsar en ella. Ahora basta con llevar el puntero a una pantalla con formulario; con multiMonitor=primary,
la secundaria (sólo fondo y reloj) nunca se lo queda.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from qt_support import QGuiApplication, app, flush_deletes, spin, wait  # noqa: E402

try:
    from PySide6.QtCore import QObject, QPoint, QPointF, Qt, QUrl
    from PySide6.QtQuick import QQuickView
    from PySide6.QtTest import QTest
except ImportError:          # pragma: no cover - depende del sistema
    QQuickView = None

GREETER = Path(__file__).resolve().parents[2] / "theme" / "sumi" / "components" / "Greeter.qml"


@unittest.skipIf(QGuiApplication is None or QQuickView is None, "PySide6 no está instalado")
class PointerFocus(unittest.TestCase):
    def setUp(self):
        app()
        self.views = []

    def tearDown(self):
        for view in self.views:
            view.close()
            view.deleteLater()
        flush_deletes()

    def make(self, mode: str, **props):
        for primary in (True, False):
            view = QQuickView()
            view.setInitialProperties({
                "primary": primary,
                "screenCount": 2,
                "cfg": {"animations": "false", "multiMonitor": mode},
                **props,
            })
            view.setResizeMode(QQuickView.ResizeMode.SizeRootObjectToView)
            view.setSource(QUrl.fromLocalFile(str(GREETER)))
            self.assertEqual(view.status(), QQuickView.Status.Ready, view.errors())
            view.resize(960, 600)
            view.show()
            self.views.append(view)
        if props.get("wayland"):    # ahí no se reclama: decide el compositor
            spin(0.4)
        else:                       # el reclamo inicial de la principal tarda 250 ms
            self.assertTrue(wait(lambda: self.views[0].isActive(), 3))
        return self.views

    def enter(self, view):
        # Un movimiento fuera y otro dentro: la entrada del puntero, como al cruzar el borde entre monitores.
        QTest.mouseMove(view, QPoint(480, 300))
        QTest.mouseMove(view, QPoint(500, 320))
        spin(0.1)

    def test_keyboard_follows_the_pointer_between_screens(self):
        primary, secondary = self.make("all")
        self.enter(secondary)
        self.assertTrue(wait(secondary.isActive, 2), "el puntero en la secundaria le da el teclado")
        self.enter(primary)
        self.assertTrue(wait(primary.isActive, 2), "y al volver, la principal lo recupera")
        # Las teclas van a la pantalla del puntero.
        greeter = primary.rootObject()
        greeter.expand()
        greeter.findChild(QObject, "usernameField").setProperty("text", "pointer-test")
        greeter.focusField()
        spin(0.1)
        pw = greeter.findChild(QObject, "passwordField")
        before = len(pw.property("text"))
        QTest.keyClick(QGuiApplication.focusWindow(), "a")
        self.assertEqual(len(pw.property("text")), before + 1)

    def test_a_resting_pointer_does_not_take_the_keyboard(self):
        # Qt repite eventos de hover en la misma posición cuando la escena cambia (el reloj, una animación).
        primary, secondary = self.make("all")
        self.enter(secondary)
        self.assertTrue(wait(secondary.isActive, 2))
        primary.requestActivate()
        self.assertTrue(wait(primary.isActive, 2))
        for _ in range(3):
            QTest.mouseMove(secondary, QPoint(500, 320))
            spin(0.1)
        self.assertTrue(primary.isActive(), "sin movimiento, el teclado se queda donde está")

    def test_screen_without_form_never_takes_the_keyboard(self):
        primary, secondary = self.make("primary")
        self.enter(secondary)
        spin(0.4)
        self.assertTrue(primary.isActive(), "con multiMonitor=primary la secundaria sólo muestra fondo y reloj")
        self.assertFalse(secondary.isActive())

    def test_wayland_hides_the_system_cursor_under_the_drawn_one(self):
        # Botones y campos piden su propio cursor: si alguno ganara, se verían dos punteros.
        view = self.make("all", wayland=True)[0]
        greeter = view.rootObject()
        greeter.expand()
        spin(0.2)
        for name in ("passwordField", "submitButton", "clock"):
            item = greeter.findChild(QObject, name)
            p = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
            QTest.mouseMove(view, p + QPoint(1, 0))
            QTest.mouseMove(view, p)
            spin(0.05)
            self.assertEqual(view.cursor().shape(), Qt.CursorShape.BlankCursor, name)

    def test_wayland_asks_for_full_colour_depth(self):
        # Sin alfa, Qt escogía RGB565 con weston y el fondo salía a bandas.
        self.assertEqual(self.make("all", wayland=True)[0].requestedFormat().alphaBufferSize(), 8)

    def test_x11_keeps_the_system_cursor(self):
        view = self.make("all", wayland=False)[0]
        view.rootObject().expand()
        spin(0.2)
        item = view.rootObject().findChild(QObject, "submitButton")
        p = item.mapToScene(QPointF(item.width() / 2, item.height() / 2)).toPoint()
        QTest.mouseMove(view, p + QPoint(1, 0))
        QTest.mouseMove(view, p)
        spin(0.05)
        self.assertEqual(view.cursor().shape(), Qt.CursorShape.PointingHandCursor)


if __name__ == "__main__":
    unittest.main()
