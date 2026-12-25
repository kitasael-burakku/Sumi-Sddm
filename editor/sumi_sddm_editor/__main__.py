"""Arranque del editor: `python3 -m sumi_sddm_editor` (o el lanzador `editor/sumi-sddm-editor`)."""
from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main(argv: list[str] | None = None) -> int:
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QGuiApplication, QIcon
    from PySide6.QtQml import QQmlApplicationEngine
    from PySide6.QtQuickControls2 import QQuickStyle

    from .audio import AudioFeed
    from .backend import Backend

    argv = sys.argv if argv is None else argv
    # Fusion sigue la paleta del sistema en cualquier escritorio; quien quiera otro estilo usa la variable de Qt.
    if not os.environ.get("QT_QUICK_CONTROLS_STYLE"):
        QQuickStyle.setStyle("Fusion")
    app = QGuiApplication(argv)
    app.setApplicationName("sumi-sddm-editor")
    app.setApplicationDisplayName("Sumi Settings")
    app.setDesktopFileName("sumi-sddm-editor")
    # El del tema de iconos (el paquete lo instala en hicolor); desde el repositorio, el SVG de editor/.
    icon = QIcon.fromTheme("sumi-sddm-editor")
    if icon.isNull() and (HERE.parent / "icon.svg").is_file():
        icon = QIcon(str(HERE.parent / "icon.svg"))
    app.setWindowIcon(icon)

    backend = Backend()
    music = AudioFeed()
    engine = QQmlApplicationEngine()
    engine.setInitialProperties({
        "backend": backend,
        "music": music,
        "reduceMotion": os.environ.get("SUMI_SETTINGS_REDUCE_MOTION") == "1",
    })
    engine.load(QUrl.fromLocalFile(str(HERE / "Main.qml")))
    if not engine.rootObjects():
        return 1

    app.aboutToQuit.connect(music.shutdown)
    app.aboutToQuit.connect(backend.shutdown)
    music.watch(engine.rootObjects()[0])
    backend.load()
    code = app.exec()
    # La ventana antes que el backend: al revés, sus enlaces se reevalúan con `backend` ya nulo y QML avisa
    # («Cannot read property … of null»). Python no garantiza en qué orden suelta las variables locales.
    del engine
    del music
    del backend
    return code


if __name__ == "__main__":
    sys.exit(main())
