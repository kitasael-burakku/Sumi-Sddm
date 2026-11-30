"""Click the real Qt panel across independent QML engines, as used by SDDM.

Run with QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
and QT_IM_MODULE=qtvirtualkeyboard.
"""

from pathlib import Path

from PySide6.QtCore import QObject, QPointF, Qt, QUrl
from PySide6.QtGui import QGuiApplication
from PySide6.QtQuick import QQuickView
from PySide6.QtTest import QTest
from shiboken6 import delete


def items(item):
    yield item
    for child in item.childItems():
        yield from items(child)


def main():
    app = QGuiApplication([])
    theme = Path(__file__).resolve().parents[2] / "theme" / "sumi" / "components"
    views = []
    for primary in (True, False):
        view = QQuickView()
        view.setInitialProperties({
            "primary": primary,
            "screenCount": 2,
            "cfg": {"animations": "false"},
        })
        view.setResizeMode(QQuickView.SizeRootObjectToView)
        view.setSource(QUrl.fromLocalFile(str(theme / "Greeter.qml")))
        assert view.status() == QQuickView.Ready, view.errors()
        view.resize(1280, 800)
        view.show()
        views.append(view)

    greeters = [view.rootObject() for view in views]
    docks = [greeter.findChild(QObject, "keyboardDock") for greeter in greeters]
    QTest.qWait(350)  # El reclamo inicial de foco de la principal tarda 250 ms.
    panel = docks[0].property("panel")
    assert panel is not None and docks[1].property("panel") is None
    assert greeters[1].property("keyboardComponent") is None

    passwords = [greeter.findChild(QObject, "passwordField") for greeter in greeters]
    for index in (0, 1, 0):
        view, greeter, pw = views[index], greeters[index], passwords[index]
        view.requestActivate()
        assert QTest.qWaitForWindowActive(view, 2000)
        greeter.expand()
        greeter.findChild(QObject, "usernameField").setProperty("text", "audit-test")
        greeter.focusField()
        QTest.qWait(100)
        assert view.activeFocusItem().parentItem() == pw
        assert docks[index].property("panel") == panel
        assert docks[1 - index].property("panel") is None
        assert panel.window() == view

        greeter.toggleKeyboard()
        QTest.qWait(150)
        assert panel.property("active")
        key = next(item for item in items(panel) if item.isVisible() and item.property("key") == Qt.Key_Q)
        center = key.mapToScene(QPointF(key.width() / 2, key.height() / 2)).toPoint()
        before = [len(field.property("text")) for field in passwords]
        QTest.mouseClick(view, Qt.LeftButton, pos=center)
        assert len(pw.property("text")) == before[index] + 1
        assert len(passwords[1 - index].property("text")) == before[1 - index]
        QTest.keyClick(view, Qt.Key_A)
        assert len(pw.property("text")) == before[index] + 2
        greeter.toggleKeyboard()

    # SDDM actualiza la lista de pantallas antes de destruir la vista que desaparece.
    greeters[1].setProperty("screenCount", 1)
    assert greeters[1].property("keyboardComponent") is None
    delete(views.pop())
    greeters[0].setProperty("screenCount", 1)
    greeters[0].toggleKeyboard()
    QTest.qWait(150)
    before = len(passwords[0].property("text"))
    QTest.mouseClick(views[0], Qt.LeftButton, pos=center)
    assert len(passwords[0].property("text")) == before + 1

    views[0].close()
    app.processEvents()
    print("Two QML engines: the same panel follows focus, and both keyboards type on each view.")


if __name__ == "__main__":
    main()
