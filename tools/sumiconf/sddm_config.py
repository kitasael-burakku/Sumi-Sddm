"""Lectura conservadora de Current y ThemeDir según el orden de SDDM 0.21."""
from __future__ import annotations

import os
import re
import stat
from dataclasses import dataclass
from pathlib import Path

DEFAULT_THEME_DIR = "/usr/share/sddm/themes"
KEYS = ("Current", "ThemeDir")
NUMBERED = re.compile(r"^([0-9]{2})-")
MAX_CONF = 1 << 20


@dataclass(frozen=True)
class Selection:
    current: str | None
    source: str | None
    directory: str | None


def line_fields(raw: bytes) -> tuple[str | None, str | None, str]:
    """Qt lee hasta LF, descarta BOM, espacios y comentarios #, y evalúa = antes que las secciones."""
    line = raw.decode("utf-8-sig", "replace").partition("#")[0].strip()
    key, sep, value = line.partition("=")
    if sep:
        return None, key.strip(), value.strip()
    if line.startswith("[") and line.endswith("]"):
        return line[1:-1], None, ""
    return None, None, ""


def theme_fields(data: bytes) -> dict[str, str]:
    fields = {}
    section = None
    for raw in data.split(b"\n"):
        header, key, value = line_fields(raw)
        if header is not None:
            section = header
        elif section == "Theme" and key in KEYS:
            fields[key] = value
    return fields


def read_fields(path: Path) -> dict[str, str | None]:
    try:
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC), "rb") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                return dict.fromkeys(KEYS)
            data = stream.read(MAX_CONF + 1)
    except FileNotFoundError:
        return {}
    except OSError:
        return dict.fromkeys(KEYS)
    return theme_fields(data) if len(data) <= MAX_CONF else dict.fromkeys(KEYS)


def dropins(directory: Path) -> list[tuple[Path, dict]]:
    try:
        entries = list(directory.iterdir())
    except (FileNotFoundError, NotADirectoryError):
        return []
    except OSError:
        return [(directory, dict.fromkeys(KEYS))]
    result = []
    for path in entries:
        if path.name.startswith("."):
            continue
        try:
            if not stat.S_ISREG(path.stat().st_mode):
                continue
        except FileNotFoundError:
            continue
        except OSError:
            result.append((path, dict.fromkeys(KEYS)))
            continue
        result.append((path, read_fields(path)))
    return result


def last_value(choices: list[tuple[Path, str | None]]) -> tuple[str | None, str | None]:
    if len(choices) == 1:
        path, value = choices[0]
        return value, str(path) if value is not None else None
    # QDir usa QCollator y el locale del daemon puede ser distinto. Dos dígitos iniciales
    # distintos fijan la prioridad. Un empate de nombres se evita si todos dan el mismo valor.
    ranks = [NUMBERED.match(path.name) for path, _ in choices]
    if all(ranks) and len({rank[1] for rank in ranks}) == len(choices):
        path, value = choices[max(range(len(choices)), key=lambda i: ranks[i][1])]
        return value, str(path) if value is not None else None
    value = choices[0][1]
    return (value, None) if all(candidate == value for _, candidate in choices) else (None, None)


def read(main: Path, directories: list[Path]) -> Selection:
    values = {"Current": ("", "default"), "ThemeDir": (DEFAULT_THEME_DIR, "default")}
    for tier in [*(dropins(path) for path in directories), [(main, read_fields(main))]]:
        for key in KEYS:
            choices = [(path, fields[key]) for path, fields in tier if key in fields]
            if choices:
                values[key] = last_value(choices)
    return Selection(*values["Current"], values["ThemeDir"][0])
