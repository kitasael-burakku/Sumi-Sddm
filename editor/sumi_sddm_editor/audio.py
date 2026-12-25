"""La música que suena, en niveles por banda, para que el borde líquido de la ventana la siga.

Lo hace `cava` (dependencia opcional) sobre la salida de audio del sistema: lo que suena por los altavoces, no el
micrófono. De cada lectura sólo queda la última en memoria; no se graba ni se envía nada. Sin `cava`, la ventana es
la misma, quieta.

`cava` sólo corre mientras hace falta: con la opción activada, el movimiento permitido (`wanted`, lo dice la ventana) y
la ventana a la vista (al cambiar de escritorio o minimizarla, se para).
"""
from __future__ import annotations

import shutil

from PySide6.QtCore import Property, QEvent, QObject, QProcess, QSettings, QTemporaryFile, QTimer, Signal, Slot

BANDS = 16
SCALE = 1000
CONFIG = f"""[general]
bars = {BANDS}
framerate = 30
autosens = 1
[output]
method = raw
raw_target = /dev/stdout
data_format = ascii
ascii_max_range = {SCALE}
channels = mono
bar_delimiter = 59
frame_delimiter = 10
[smoothing]
noise_reduction = 40
"""
#: Si `cava` se cierra solo (sin servidor de sonido, p. ej.), se reintenta unas pocas veces y se deja estar.
RETRIES = 3


def parse(line: bytes) -> list[float] | None:
    """`12;0;…;` → niveles de 0 a 1; None si la línea no es una lectura completa."""
    try:
        levels = [min(1.0, max(0.0, int(part) / SCALE)) for part in line.strip().strip(b";").split(b";")]
    except ValueError:
        return None
    return levels if len(levels) == BANDS else None


class AudioFeed(QObject):
    levelsChanged = Signal()
    enabledChanged = Signal()
    wantedChanged = Signal()

    def __init__(self, parent: QObject | None = None, *, program: str | None = None,
                 settings: QSettings | None = None, retry_ms: int = 2000):
        super().__init__(parent)
        self._program = shutil.which("cava") if program is None else program
        self._settings = QSettings("sumi-sddm-editor", "editor") if settings is None else settings
        self._enabled = self._settings.value("reactToMusic", True, type=bool)
        self._wanted = False
        self._exposed = False
        self._window = None
        self._levels: list[float] = []
        self._buffer = b""
        self._process: QProcess | None = None
        self._config: QTemporaryFile | None = None
        self._failures = 0
        self._retry = QTimer(self)
        self._retry.setSingleShot(True)
        self._retry.setInterval(retry_ms)
        self._retry.timeout.connect(self._sync)

    # ---- lo que lee la ventana ---------------------------------------------------------------------------------------
    @Property(bool, constant=True)
    def available(self) -> bool:
        return bool(self._program)

    @Property("QVariantList", notify=levelsChanged)
    def levels(self) -> list:
        return self._levels

    def _get_enabled(self) -> bool:
        return self._enabled

    def _set_enabled(self, value: bool) -> None:
        if value != self._enabled:
            self._enabled = value
            self._settings.setValue("reactToMusic", value)
            self._failures = 0
            self.enabledChanged.emit()
            self._sync()

    enabled = Property(bool, _get_enabled, _set_enabled, notify=enabledChanged)

    def _get_wanted(self) -> bool:
        return self._wanted

    def _set_wanted(self, value: bool) -> None:
        if value != self._wanted:
            self._wanted = value
            self.wantedChanged.emit()
            self._sync()

    wanted = Property(bool, _get_wanted, _set_wanted, notify=wantedChanged)

    @property
    def running(self) -> bool:
        return self._process is not None

    # ---- cuándo ------------------------------------------------------------------------------------------------------
    def watch(self, window) -> None:
        """Sigue si `window` (QWindow) está a la vista."""
        self._window = window
        window.installEventFilter(self)
        self._see(window.isExposed())

    def eventFilter(self, watched, event) -> bool:
        if event.type() == QEvent.Type.Expose:
            self._see(self._window is not None and self._window.isExposed())
        return False

    def _see(self, exposed: bool) -> None:
        if exposed != self._exposed:
            self._exposed = exposed
            self._sync()

    def _sync(self) -> None:
        if self._program and self._enabled and self._wanted and self._exposed:
            if self._process is None and self._failures <= RETRIES:
                self._start()
        else:
            self._stop()

    def _start(self) -> None:
        if self._config is None:
            config = QTemporaryFile(self)
            if not config.open():
                return
            config.write(CONFIG.encode())
            config.close()
            self._config = config
        self._buffer = b""
        process = QProcess(self)
        process.setStandardErrorFile(QProcess.nullDevice())
        process.readyReadStandardOutput.connect(self._read)
        process.finished.connect(self._ended)
        process.errorOccurred.connect(self._error)
        self._process = process
        process.start(self._program, ["-p", self._config.fileName()])

    def _read(self) -> None:
        if self._process is None:
            return
        self._buffer += bytes(self._process.readAllStandardOutput().data())
        *lines, self._buffer = self._buffer.split(b"\n")
        levels = next((found for found in map(parse, reversed(lines)) if found is not None), None)
        if levels is not None:
            self._failures = 0
            self._put(levels if any(levels) else [])

    def _put(self, levels: list[float]) -> None:
        if levels != self._levels:
            self._levels = levels
            self.levelsChanged.emit()

    def _error(self, error) -> None:
        if error == QProcess.ProcessError.FailedToStart:
            self._ended()

    def _ended(self, *_args) -> None:
        process, self._process = self._process, None
        if process is not None:
            process.deleteLater()
        self._put([])
        self._failures += 1
        if self._failures <= RETRIES:
            self._retry.start()

    def _stop(self) -> None:
        self._retry.stop()
        process, self._process = self._process, None
        if process is not None:
            process.readyReadStandardOutput.disconnect(self._read)
            process.finished.disconnect(self._ended)
            process.errorOccurred.disconnect(self._error)
            process.terminate()
            if not process.waitForFinished(500):
                process.kill()
                process.waitForFinished(500)
            process.deleteLater()
        self._put([])

    @Slot()
    def shutdown(self) -> None:
        self._wanted = False
        if self._window is not None:
            self._window.removeEventFilter(self)
            self._window = None
        self._stop()
