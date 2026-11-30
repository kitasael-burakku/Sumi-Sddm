"""Pruebas del helper privilegiado (system/sumi-sddm-helper) SIN root: raíz falsa (SUMI_SDDM_HELPER_ROOT) y un
greeter falso (SUMI_SDDM_HELPER_PROBE); una prueba usa el greeter real si está instalado. Y `sumi-sddm system`
con un pkexec falso. Nada toca /usr, /etc ni /var de verdad.

Las de transacciones, historial y fallos simulados cargan el helper EN ESTE PROCESO (sigue sin root y con la raíz
falsa) para sustituir funciones concretas por otras que fallan (ENOSPC, EACCES) o «se cuelgan» a mitad (una
excepción BaseException que nada captura: lo más parecido a un kill sin matar el proceso de pruebas).
"""
from __future__ import annotations

import contextlib
import errno
import fcntl
import importlib.machinery
import importlib.util
import io
import itertools
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest import mock

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))
from sumiconf import Schema, ini  # noqa: E402

HELPER = ROOT / "system" / "sumi-sddm-helper"
CLI = ROOT / "tools" / "sumi-sddm"
GREETER = shutil.which("sddm-greeter-qt6")
SDDM_CONF = (b"# NOTA: este archivo se lee AL FINAL\n\n[Theme]\nCurrent=orbital\n\n[General]\nInputMethod=\n")

FAKE_GREETER = r'''#!/usr/bin/env python3
# Greeter falso: lee theme.conf.user del tema como QSettings y escribe la línea `ready` del tema.
import sys
sys.path.insert(0, %(tools)r)
from pathlib import Path
from sumiconf import Schema, ini, probe
theme = Path(sys.argv[sys.argv.index("--theme") + 1])
conf = theme / "theme.conf.user"
raw = ini.parse(conf.read_text()) if conf.exists() else {}
n = probe.expected_custom(Schema.load(), raw)
print("qml: sumi-sddm: ready users=1 sessions=1 primary=true clock=24h custom=%%d" %% n, flush=True)
'''
BROKEN_GREETER = '''#!/bin/sh
echo "file:///x/sumi/components/Greeter.qml:12: TypeError: Cannot read property 'x' of null"
'''


def png(path: Path, w=640, h=400, color=(30, 60, 90)) -> bytes:
    import struct
    import zlib
    raw = b"".join(b"\x00" + bytes(color) * w for _ in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) \
        + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b"")
    path.write_bytes(data)
    return data


def package(conf: str = "", img: bytes | None = None, kind: str = "png", header: dict | None = None) -> bytes:
    c = conf.encode()
    h = header if header is not None else {"format": 1, "conf": len(c),
                                           "image": {"kind": kind, "bytes": len(img)} if img is not None else None}
    return json.dumps(h).encode() + b"\n" + c + (img or b"")


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.root = self.t / "root"
        themes = self.root / "usr/share/sddm/themes"
        shutil.copytree(ROOT / "theme" / "sumi", themes / "sumi")
        (themes / "orbital").mkdir(parents=True)
        (themes / "orbital" / "metadata.desktop").write_text("[SddmGreeterTheme]\nName=orbital\n")
        (self.root / "usr/lib/sddm/sddm.conf.d").mkdir(parents=True)
        (self.root / "usr/lib/sddm/sddm.conf.d/default.conf").write_text("[Theme]\nCurrent=\n")
        (self.root / "etc/sddm.conf.d").mkdir(parents=True)
        (self.root / "etc/sddm.conf.d/theme.conf").write_text("\n[Theme]\nCurrent=orbital\n")
        (self.root / "etc/sddm.conf").write_bytes(SDDM_CONF)
        self.theme = themes / "sumi"
        self.state = self.root / "var/lib/sumi-sddm"
        fake = self.t / "fake-greeter"
        fake.write_text(FAKE_GREETER % {"tools": str(ROOT / "tools")})
        fake.chmod(0o755)
        broken = self.t / "broken-greeter"
        broken.write_text(BROKEN_GREETER)
        broken.chmod(0o755)
        self.broken = str(broken)
        self.env = dict(os.environ, SUMI_SDDM_HELPER_ROOT=str(self.root), SUMI_SDDM_HELPER_PROBE=str(fake))
        self.schema = Schema.load()

    def tearDown(self):
        self.tmp.cleanup()

    def helper(self, *args, data: bytes = b"", env=None, rc=None):
        p = subprocess.run([sys.executable, "-I", "-B", str(HELPER), *args], input=data, capture_output=True,
                           env=env or self.env, timeout=120)
        if rc is not None:
            self.assertEqual(p.returncode, rc, p.stdout + p.stderr)
        return json.loads(p.stdout.decode().strip().splitlines()[-1]) if p.stdout.strip() else {"stderr": p.stderr}

    def ok(self, *args, data=b"", env=None):
        d = self.helper(*args, data=data, env=env, rc=0)
        self.assertTrue(d["ok"], d)
        return d

    def err(self, code, *args, data=b"", env=None):
        d = self.helper(*args, data=data, env=env, rc=1)
        self.assertEqual((d["ok"], d["code"]), (False, code), d)
        return d

    def user_files(self):
        out = {}
        if (self.theme / "theme.conf.user").exists():
            out["theme.conf.user"] = (self.theme / "theme.conf.user").read_bytes()
        for p in sorted((self.theme / "backgrounds").glob("user.*")) if (self.theme / "backgrounds").is_dir() else []:
            out["backgrounds/" + p.name] = p.read_bytes()
        return out

    def backups(self):
        """Las instantáneas del historial (desde el bloque 1; antes, backups/)."""
        d = self.state / "history"
        return sorted(p.name for p in d.glob("*.json")) if d.is_dir() else []


class StatusAndUsage(Base):
    def test_status(self):
        d = self.ok("status", "--json")
        self.assertEqual((d["installed"], d["activeTheme"], d["active"]), (True, "orbital", False))
        self.assertTrue(d["decidedBy"].endswith("/etc/sddm.conf"))
        (self.root / "etc/sddm.conf").write_text("[General]\n")
        self.assertTrue(self.ok("status")["decidedBy"].endswith("sddm.conf.d/theme.conf"))

    def test_effective_theme_respects_sections_comments_and_priority(self):
        main = self.root / "etc/sddm.conf"
        parent = self.root / "etc/sddm.conf.d"
        (parent / "theme.conf").rename(parent / "10-orbital.conf")
        dropin = parent / "90-sumi"
        dropin.write_text("[Theme] # Ajuste local\nCurrent = sumi # Tema elegido\n")
        dropin.with_name(".zz-override.conf").write_text("[Theme]\nCurrent=orbital\n")
        main.write_text("[General]\nCurrent=orbital\n[ Theme ]\nCurrent=orbital\n")
        status = self.ok("status")
        self.assertTrue(status["active"])
        self.assertEqual(status["decidedBy"], str(dropin))
        main.write_text("[Theme]\nCurrent = # Usa el tema integrado\n")
        status = self.ok("status")
        self.assertEqual(status["activeTheme"], "")
        self.assertEqual(status["decidedBy"], str(main))
        self.assertFalse(self.state.exists(), "solo lectura")

    def test_ambiguous_dropins_are_unknown_until_overridden(self):
        main = self.root / "etc/sddm.conf"
        main.unlink()
        (self.root / "etc/sddm.conf.d/Z.conf").write_text("[Theme]\nCurrent=sumi\n")
        doc = self.ok("status")
        self.assertIsNone(doc["activeTheme"])
        self.assertIsNone(doc["active"])
        self.assertFalse(doc["themeSelectionKnown"])
        self.err("io", "activate")
        self.assertFalse(main.exists())
        main.write_bytes(b"\xef\xbb\xbf[Theme] # setup\nCurrent=sumi # chosen\n[Other]part]\nCurrent=maya\n")
        doc = self.ok("status")
        self.assertEqual(doc["activeTheme"], "sumi")
        self.assertTrue(doc["active"])
        self.assertEqual(doc["decidedBy"], str(main))

    def test_custom_theme_dir_does_not_claim_the_packaged_theme(self):
        main = self.root / "etc/sddm.conf"
        main.write_text("[Theme]\nThemeDir=/srv/sddm\nCurrent=sumi\n")
        doc = self.ok("status")
        self.assertEqual((doc["activeTheme"], doc["themeDir"], doc["active"]), ("sumi", "/srv/sddm", False))
        self.err("unsupported", "activate")
        self.assertFalse((self.state / "state.json").exists())
        directory = self.root / "srv/sddm"
        directory.parent.mkdir()
        directory.symlink_to(self.theme.parent, target_is_directory=True)
        self.assertTrue(self.ok("status")["active"])
        main.write_text("[Theme]\nThemeDir=relative/themes\nCurrent=sumi\n")
        self.assertIsNone(self.ok("status")["active"])

    def test_activation_preserves_bom_comments_and_unrelated_current(self):
        main = self.root / "etc/sddm.conf"
        before = b"\xef\xbb\xbf[Theme] # header\r\nCurrent=orbital # keep\r\n[Other]part]\r\nCurrent=other\r\n"
        main.write_bytes(before)
        self.ok("activate")
        self.assertEqual(main.read_bytes(), before.replace(b"Current=orbital", b"Current=sumi"))
        self.ok("deactivate")
        self.assertEqual(main.read_bytes(), before)

    def test_deactivate_can_restore_an_explicit_empty_theme_after_an_edit(self):
        main = self.root / "etc/sddm.conf"
        main.write_text("[Theme]\nCurrent=\n")
        self.ok("activate")
        main.write_bytes(main.read_bytes() + b"# later edit\n")
        self.ok("deactivate")
        self.assertEqual(main.read_bytes(), b"[Theme]\nCurrent=\n# later edit\n")

    def test_usage_and_refusals(self):
        self.assertEqual(self.helper("bogus", rc=2)["code"], "usage")
        self.assertEqual(self.helper("apply", "extra", rc=2)["code"], "usage")
        env = {k: v for k, v in self.env.items() if not k.startswith("SUMI_SDDM_HELPER")}
        self.assertEqual(self.helper("apply", env=env, rc=1)["code"], "unsupported")

    @unittest.skipIf(os.geteuid() == 0, "requiere usuario sin privilegios")
    def test_status_marks_an_unreadable_sddm_selection_as_unknown(self):
        conf = self.root / "etc/sddm.conf"
        conf.chmod(0)
        try:
            self.assertIs(self.ok("status")["themeSelectionKnown"], False)
        finally:
            conf.chmod(0o644)

    def test_missing_theme(self):
        shutil.rmtree(self.theme)
        self.err("missing", "apply", data=package())

    def test_busy(self):
        self.state.mkdir(parents=True, mode=0o700)
        fd = os.open(self.state / "lock", os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(fd, fcntl.LOCK_EX)
            self.err("busy", "reset")
        finally:
            os.close(fd)


class Apply(Base):
    def test_apply_writes_only_validated_files(self):
        img = png(self.t / "w.png")
        conf = 'accentColor="#FF8800"\nbackground="backgrounds/user.png"\nclockFormat=12h\n'
        d = self.ok("apply", data=package("[General]\n" + conf, img))
        self.assertTrue(d["changed"] and d["probe"]["ok"])
        self.assertEqual(d["probe"]["expectCustom"], 3)
        files = self.user_files()
        self.assertEqual(set(files), {"theme.conf.user", "backgrounds/user.png"})
        self.assertEqual(files["backgrounds/user.png"], img)
        text = files["theme.conf.user"].decode()
        self.assertIn('accentColor="#ff8800"', text, "se escribe el valor normalizado, no el texto recibido")
        self.assertIn("aplicado por sumi-sddm-helper", text)
        self.assertEqual((self.theme / "theme.conf.user").stat().st_mode & 0o777, 0o644)
        self.assertEqual(self.state.stat().st_mode & 0o777, 0o700)
        self.assertEqual(len(self.backups()), 2, "la referencia (el tema vacío de antes) y lo aplicado")
        again = self.ok("apply", data=package("[General]\n" + conf, img))
        self.assertFalse(again["changed"])
        self.assertEqual(len(self.backups()), 2, "sin cambios, sin respaldo")
        log = (self.state / "log").read_text()
        self.assertIn(" apply ok", log)
        self.assertNotIn("ff8800", log.lower(), "el registro no lleva valores")

    def test_bad_input_writes_nothing(self):
        img = png(self.t / "w.png")
        cases = [
            b"not json\n",
            json.dumps({"format": 2, "conf": 0, "image": None}).encode() + b"\n",
            json.dumps({"format": 1, "conf": 0, "image": None, "x": 1}).encode() + b"\n",
            json.dumps({"format": 1, "conf": 70000, "image": None}).encode() + b"\n",
            json.dumps({"format": 1, "conf": True, "image": None}).encode() + b"\n",
            package("[General]\nnotchRadius=banana\n"),
            package("[General]\nbackground=\"backgrounds/user.png\"\n"),               # sin imagen
            package("[General]\naccentColor=\"#ff0000\"\n", img),                        # imagen sin background
            package("[General]\nbackground=\"backgrounds/user.jpg\"\n", img, "jpg"),     # tipo que no es
            package("[General]\n") + b"extra",                                           # datos de más
            package("[General]\nclockFormat=12h\n")[:-3],                                # truncado
            package("", b"x" * 64, "png", {"format": 1, "conf": 0, "image": {"kind": "png", "bytes": 64}}),
            package("[General]\n", None, header={"format": 1, "conf": 9, "image": None})[:-1] + b"\xff",
            json.dumps({"format": 1, "conf": 0, "image": {"kind": "gif", "bytes": 100}}).encode() + b"\n",
            b"x" * 5000,
        ]
        before = self.user_files()
        for data in cases:
            with self.subTest(data=data[:60]):
                self.err("invalid", "apply", data=data)
        self.assertEqual(self.user_files(), before)
        self.assertEqual(self.backups(), [])

    def test_failed_probe_writes_nothing(self):
        env = dict(self.env, SUMI_SDDM_HELPER_PROBE=self.broken)
        d = self.err("probe", "apply", data=package("[General]\nclockFormat=12h\n"), env=env)
        self.assertTrue(any("TypeError" in p for p in d["problems"]))
        self.assertEqual(self.user_files(), {})
        self.assertEqual(self.backups(), [])

    def test_symlinks_are_refused(self):
        victim = self.t / "victim"
        victim.write_text("keep")
        (self.theme / "theme.conf.user").symlink_to(victim)
        self.err("io", "apply", data=package("[General]\nclockFormat=12h\n"))
        self.assertEqual(victim.read_text(), "keep")
        (self.theme / "theme.conf.user").unlink()
        elsewhere = self.t / "elsewhere"
        elsewhere.mkdir()
        (self.theme / "backgrounds").symlink_to(elsewhere)
        img = png(self.t / "w.png")
        self.err("io", "apply", data=package('[General]\nbackground="backgrounds/user.png"\n', img))
        self.assertEqual(list(elsewhere.iterdir()), [])

    def test_group_writable_theme_is_refused(self):
        self.theme.chmod(0o775)
        self.err("io", "apply", data=package("[General]\nclockFormat=12h\n"))

    def test_reset_and_rollback_chain(self):
        img = png(self.t / "w.png")
        a = package('[General]\nbackground="backgrounds/user.png"\nclockFormat=12h\n', img)
        self.ok("apply", data=a)
        first = self.user_files()
        self.ok("apply", data=package("[General]\nnotchRadius=30\n"))
        self.assertEqual(set(self.user_files()), {"theme.conf.user"}, "el wallpaper viejo se quita")
        second = self.user_files()
        self.ok("reset")
        self.assertEqual(self.user_files(), {})
        self.assertFalse(self.ok("reset")["changed"])
        self.ok("rollback")
        self.assertEqual(self.user_files(), second, "rollback deshace el reset")
        self.ok("rollback")
        self.assertEqual(self.user_files(), first, "y el siguiente, el cambio anterior (en cadena, no alterna)")
        self.ok("rollback")
        self.assertEqual(self.user_files(), {}, "hasta el tema de antes del primer apply")
        d = self.err("missing", "rollback")
        self.assertTrue(d["noHistory"])
        self.assertEqual(self.user_files(), {})


class Activation(Base):
    def conf(self):
        return (self.root / "etc/sddm.conf").read_bytes()

    def test_activate_and_exact_restore(self):
        d = self.ok("activate")
        self.assertEqual((d["changed"], d["activeTheme"], d["previousTheme"]), (True, "sumi", "orbital"))
        self.assertEqual(self.conf(), SDDM_CONF.replace(b"Current=orbital", b"Current=sumi"),
                         "sólo cambia el valor de Current")
        self.assertFalse(self.ok("activate")["changed"], "idempotente")
        self.assertTrue(self.ok("status")["active"])
        d = self.ok("deactivate")
        self.assertEqual(d["activeTheme"], "orbital")
        self.assertEqual(self.conf(), SDDM_CONF, "se repone byte a byte")
        self.assertFalse(self.ok("deactivate")["changed"])

    def test_activate_without_theme_section(self):
        (self.root / "etc/sddm.conf").write_bytes(b"[General]\nNumlock=on")
        self.ok("activate")
        self.assertEqual(self.conf(), b"[General]\nNumlock=on\n\n[Theme]\nCurrent=sumi\n")
        self.ok("deactivate")
        self.assertEqual(self.conf(), b"[General]\nNumlock=on")

    def test_duplicate_current_and_crlf(self):
        original = b"[Theme]\r\nCurrent=orbital\r\n# x\r\nCurrent = maya\r\n"
        (self.root / "etc/sddm.conf").write_bytes(original)
        self.ok("activate")
        self.assertEqual(self.conf(), b"[Theme]\r\nCurrent=sumi\r\n# x\r\nCurrent = sumi\r\n")
        self.ok("deactivate")
        self.assertEqual(self.conf(), original)

    def test_deactivate_keeps_later_edits(self):
        self.ok("activate")
        edited = self.conf().replace(b"InputMethod=", b"InputMethod=qtvirtualkeyboard")
        (self.root / "etc/sddm.conf").write_bytes(edited)
        self.ok("deactivate")
        self.assertEqual(self.conf(), edited.replace(b"Current=sumi", b"Current=orbital"),
                         "edición posterior conservada; sólo vuelve Current")

    def test_deactivate_to_named_theme(self):
        self.ok("activate")
        self.err("invalid", "deactivate", "../../etc")
        self.err("invalid", "deactivate", "nonexistent")
        self.err("invalid", "deactivate", "sumi")
        self.assertEqual(self.ok("deactivate", "orbital")["activeTheme"], "orbital")

    def test_failed_probe_blocks_activation(self):
        env = dict(self.env, SUMI_SDDM_HELPER_PROBE=self.broken)
        self.err("probe", "activate", env=env)
        self.assertEqual(self.conf(), SDDM_CONF)

    def test_symlinked_sddm_conf_is_refused(self):
        real = self.t / "real.conf"
        real.write_bytes(SDDM_CONF)
        (self.root / "etc/sddm.conf").unlink()
        (self.root / "etc/sddm.conf").symlink_to(real)
        self.err("io", "activate")
        self.assertEqual(real.read_bytes(), SDDM_CONF)


@unittest.skipUnless(GREETER, "sddm-greeter-qt6 no está instalado")
class RealGreeterProbe(Base):
    def test_real_greeter_reads_the_staged_copy(self):
        env = dict(self.env, SUMI_SDDM_HELPER_PROBE=GREETER)
        img = png(self.t / "w.png", 1280, 720)
        d = self.ok("apply", data=package('[General]\nbackground="backgrounds/user.png"\nclockFormat=12h\n'
                                          'accentColor="#ff8800"\n', img), env=env)
        self.assertTrue(d["probe"]["ok"], d)
        self.assertIn("custom=3", d["probe"]["ready"])


class CliBase(Base):
    def setUp(self):
        super().setUp()
        bindir = self.t / "bin"
        bindir.mkdir()
        (bindir / "pkexec").write_text(f'#!/bin/sh\nexec {sys.executable} -I -B "$@"\n')
        (bindir / "pkexec").chmod(0o755)
        (bindir / "pkexec-deny").write_text("#!/bin/sh\nexit 126\n")
        (bindir / "pkexec-deny").chmod(0o755)
        self.home = self.t / "home"
        self.env.update(HOME=str(self.home), XDG_CONFIG_HOME=str(self.home / "cfg"),
                        XDG_CACHE_HOME=str(self.home / "cache"), SUMI_SDDM_HELPER=str(HELPER),
                        SUMI_SDDM_PKEXEC=str(bindir / "pkexec"))
        self.deny = str(bindir / "pkexec-deny")

    def cli(self, *args, env=None, rc=0):
        p = subprocess.run([sys.executable, "-B", str(CLI), *args, "--json"], env=env or self.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, rc, p.stdout + p.stderr)
        return json.loads(p.stdout)


class CliSystem(CliBase):
    def test_apply_status_activate_through_cli(self):
        self.cli("config", "set", "clockFormat=12h", "accentColor=#ff8800")
        src = self.t / "pic.png"
        png(src, 800, 600)
        self.cli("wallpaper", "set", str(src))
        st = self.cli("system", "status")
        self.assertEqual((st["installed"], st["inSync"]), (True, False))
        d = self.cli("system", "apply")
        self.assertTrue(d["changed"])
        self.assertEqual(d["stamp"], self.cli("config", "show")["stamp"])
        st = self.cli("system", "status")
        self.assertTrue(st["inSync"], st)
        self.cli("config", "set", "clockFormat=24h")
        self.assertFalse(self.cli("system", "status")["inSync"], "un cambio posterior se nota")
        self.assertEqual(self.cli("system", "activate")["activeTheme"], "sumi")
        self.assertEqual(self.cli("system", "deactivate")["activeTheme"], "orbital")

    def test_denied_and_helper_errors(self):
        env = dict(self.env, SUMI_SDDM_PKEXEC=self.deny)
        d = self.cli("system", "apply", env=env, rc=1)
        self.assertEqual((d["code"], d["reason"], d["message"]),
                         ("denied", "cancelled", "Authentication cancelled; nothing changed"))
        # El helper (root) responde en español: la CLI añade el inglés por código y deja pasar los detalles.
        fake = self.t / "bin" / "pkexec-probe"
        fake.write_text("#!/bin/sh\necho '{\"ok\": false, \"api\": 1, \"code\": \"probe\", "
                        "\"error\": \"el tema falló\", \"problems\": [\"Main.qml:1: boom\"]}'\nexit 1\n")
        fake.chmod(0o755)
        d = self.cli("system", "apply", env=dict(self.env, SUMI_SDDM_PKEXEC=str(fake)), rc=1)
        self.assertEqual((d["code"], d["error"], d["problems"]), ("probe", "el tema falló", ["Main.qml:1: boom"]))
        self.assertEqual(d["message"], "The theme failed its test with these settings; nothing changed")
        shutil.rmtree(self.theme)
        self.assertEqual(self.cli("system", "apply", rc=1)["code"], "missing")
        env = dict(self.env, SUMI_SDDM_HELPER=str(self.t / "nope"))
        self.assertEqual(self.cli("system", "status", env=env, rc=1)["code"], "missing")



# ── Bloque 1 (2026-11-29): errores, transacciones, historial en cadena, migración ─────────────────────────────────
_counter = itertools.count()
ENOSPC = lambda: OSError(errno.ENOSPC, "No space left on device")  # noqa: E731
FAKE_PROBE = {"ok": True, "problems": [], "ready": "qml: sumi-sddm: ready users=1 sessions=1", "expectCustom": 0}


class Crash(BaseException):
    """Un corte a mitad (kill, apagón): el helper no la captura, como no puede capturar un SIGKILL."""


def load_helper(env: dict):
    """El helper como módulo de este proceso, con la raíz falsa (sin root: las garantías de modo prueba siguen)."""
    name = f"sumi_helper_{next(_counter)}"
    loader = importlib.machinery.SourceFileLoader(name, str(HELPER))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    with mock.patch.dict(os.environ, env, clear=True):
        loader.exec_module(mod)
    return mod


@contextlib.contextmanager
def txn_unlink(h, hook):
    """Intercepta el borrado del diario del helper `h` (hook(real, path, missing_ok)); el resto de unlink, igual.
    Se parchea el método en vez de crear subclases de Path dentro de las pruebas."""
    real = Path.unlink

    def unlink(self, missing_ok=False):
        if self == h.TXN:
            return hook(real, self, missing_ok)
        return real(self, missing_ok=missing_ok)
    with mock.patch.object(type(h.TXN), "unlink", unlink):
        yield


class ClosedPipe(io.StringIO):
    def write(self, s):
        raise BrokenPipeError(errno.EPIPE, "Broken pipe")


def radius_conf(n: int) -> bytes:
    schema = Schema.load()
    return ini.render(schema, {"notchRadius": n}, ini.APPLIED_HEADER).encode()


class InProcess(Base):
    """La prueba previa se sustituye (aquí se prueba el estado, no el greeter) para que cada operación sea rápida."""

    def setUp(self):
        super().setUp()
        self.h = self.fresh()

    def tearDown(self):
        # Cada prueba carga su propio módulo del helper: se suelta ya, no al cerrar el intérprete.
        self.h = None
        import gc
        gc.collect()
        super().tearDown()

    def fresh(self):
        h = load_helper(self.env)
        h.require_probe = lambda files: dict(FAKE_PROBE)
        return h

    def run_h(self, *args, data=b"", h=None):
        out = io.StringIO()
        stdin = types.SimpleNamespace(buffer=io.BytesIO(data))
        with mock.patch.object(sys, "stdin", stdin), contextlib.redirect_stdout(out), \
                contextlib.redirect_stderr(io.StringIO()):
            rc = (h or self.h).main(list(args))
        return rc, json.loads(out.getvalue().strip().splitlines()[-1])

    def ok_h(self, *args, data=b"", h=None):
        rc, d = self.run_h(*args, data=data, h=h)
        self.assertEqual((rc, d["ok"]), (0, True), d)
        return d

    def err_h(self, code, *args, data=b"", h=None):
        rc, d = self.run_h(*args, data=data, h=h)
        self.assertEqual((rc, d["ok"], d["code"]), (1, False, code), d)
        return d

    def radius(self):
        f = self.theme / "theme.conf.user"
        return int(ini.parse(f.read_text())["notchRadius"]) if f.exists() else None

    def apply_r(self, n, h=None):
        return self.ok_h("apply", data=package(f"[General]\nnotchRadius={n}\n"), h=h)

    def state_doc(self):
        return json.loads((self.state / "state.json").read_text())

    def visible(self):
        """Lo que ve el greeter y lo que decide el historial: debe quedar igual si una operación «no cambió nada»."""
        out = {"etc/sddm.conf": (self.root / "etc/sddm.conf").read_bytes()}
        for base in (self.theme,):
            for f in sorted(base.rglob("*")):
                if f.is_file():
                    out[str(f.relative_to(self.root))] = f.read_bytes()
        for name in ("state.json", "transaction.json"):
            f = self.state / name
            out[name] = f.read_bytes() if f.exists() else None
        out["history"] = self.backups()
        return out

    def everything(self):
        """Todo el estado salvo el registro y el cerrojo: para «no escribe NADA»."""
        out = self.visible()
        for f in sorted(self.state.rglob("*")) if self.state.exists() else []:
            if f.is_file() and f.name not in ("log", "lock"):
                out[str(f.relative_to(self.root))] = f.read_bytes()
        return out

    def fail_writes(self, pred, exc=ENOSPC, after: int = 0, times: int | None = None, h=None):
        """write_atomic falla para los destinos que cumplen `pred`, tras `after` aciertos y `times` veces."""
        h = h or self.h
        real = h.write_atomic
        seen = {"n": 0, "failed": 0}

        def wrapper(dest, data, *a, **k):
            if pred(Path(dest)):
                seen["n"] += 1
                if seen["n"] > after and (times is None or seen["failed"] < times):
                    seen["failed"] += 1
                    raise exc()
            return real(dest, data, *a, **k)
        h.write_atomic = wrapper


class ErrorHandling(InProcess):
    def test_huge_integers_are_rejected_before_int(self):
        d = self.err("invalid", "apply", data=package("[General]\nnotchRadius=" + "9" * 5000 + "\n"))
        self.assertIn("fuera de rango", d["error"])
        self.ok("apply", data=package("[General]\nnotchIdleCollapse=" + "0" * 5000 + "\n"))
        self.assertIn("notchIdleCollapse=0", (self.theme / "theme.conf.user").read_text())

    def test_unexpected_exception_is_json_internal(self):
        def boom(_args):
            raise ValueError("boom")
        self.h.VERBS["reset"] = boom
        d = self.err_h("internal", "reset")
        self.assertIn("ValueError", d["error"])
        self.assertIn(" reset error:internal", (self.state / "log").read_text())

    def test_corrupt_journal_is_quarantined(self):
        self.state.mkdir(parents=True, mode=0o700)
        (self.state / "transaction.json").write_text("{not json")
        d = self.ok("probe")
        self.assertEqual(d["recovered"]["action"], "quarantined")
        self.assertFalse((self.state / "transaction.json").exists())
        self.assertEqual((self.state / d["recovered"]["file"]).read_text(), "{not json")

    def test_missing_sddm_user_is_reported(self):
        h = load_helper({k: v for k, v in self.env.items() if k != "SUMI_SDDM_HELPER_PROBE"})
        with mock.patch.object(h.pwd, "getpwnam", side_effect=KeyError("sddm")):
            d = self.err_h("missing", "probe", h=h)
        self.assertIn("sddm", d["error"])


class Transactions(InProcess):
    """M1: nunca `ok:false` con el tema cambiado sin decirlo; todo lo previo se comprueba antes de tocarlo."""

    def test_corrupt_state_stops_every_verb_before_any_change(self):
        self.apply_r(30)
        (self.state / "state.json").write_text("{broken")
        before = self.visible()
        for verb, data in (("apply", package("[General]\nnotchRadius=31\n")), ("reset", b""), ("rollback", b""),
                           ("activate", b""), ("deactivate", b"")):
            with self.subTest(verb=verb):
                d = self.err_h("io", verb, data=data) if verb != "deactivate" else self.run_h(verb)[1]
                if verb == "deactivate":       # Sumi no está activo: nada que hacer, y nada se toca
                    self.assertFalse(d["changed"])
                else:
                    self.assertTrue(d["stateDamaged"], d)
                self.assertEqual(self.visible(), before)
        self.assertEqual(self.radius(), 30)

    def test_named_deactivate_recovers_with_corrupt_state(self):
        self.ok_h("activate")
        (self.state / "state.json").write_text("{broken")
        self.assertTrue(self.err_h("io", "deactivate")["stateDamaged"], "sin tema: no sabe a cuál volver")
        d = self.ok_h("deactivate", "orbital")
        self.assertEqual(d["activeTheme"], "orbital")
        self.assertEqual((self.state / d["stateQuarantined"]).read_text(), "{broken", "apartado, no borrado")
        self.assertEqual(self.state_doc()["format"], 2)

    def test_state_write_failure_changes_nothing(self):
        self.apply_r(30)
        before = self.visible()
        self.fail_writes(lambda p: p.name == "state.json")
        d = self.err_h("io", "apply", data=package("[General]\nnotchRadius=31\n"))
        self.assertIn("no se ha cambiado nada", d["error"])
        self.assertEqual(self.visible(), before)

    def test_state_directory_sync_failure_after_rename_restores_previous_cursor(self):
        self.apply_r(30)
        before = self.visible()
        cursor = self.state_doc()["cursor"]
        real_sync = self.h.fsync_dir

        def fail_after_state_rename(directory):
            if directory == self.state and self.h.TXN.exists() and self.state_doc()["cursor"] != cursor:
                raise OSError(errno.EIO, "state directory sync failed")
            real_sync(directory)

        self.h.fsync_dir = fail_after_state_rename
        d = self.err_h("io", "apply", data=package("[General]\nnotchRadius=31\n"))
        self.assertNotIn("incomplete", d)
        self.assertEqual(self.visible(), before)

    def test_failed_state_restore_preserves_journal_for_recovery(self):
        self.apply_r(30)
        before = self.visible()
        real_save = self.h.save_state
        cursor = self.state_doc()["cursor"]

        def fail_both_saves(st):
            if st["cursor"] != cursor:
                real_save(st)
            raise OSError(errno.EIO, "state write failed")

        self.h.save_state = fail_both_saves
        d = self.err_h("io", "apply", data=package("[General]\nnotchRadius=31\n"))
        self.assertTrue(d["incomplete"])
        self.assertEqual(self.radius(), 30)
        self.assertTrue(self.h.TXN.is_file())
        self.assertEqual(self.ok("probe")["recovered"]["action"], "reverted")
        self.assertEqual(self.visible(), before)

    def test_journal_write_failure_changes_nothing(self):
        self.apply_r(30)
        before = self.visible()
        self.fail_writes(lambda p: p.name == "transaction.json", exc=lambda: PermissionError(errno.EACCES, "denied"))
        self.err_h("io", "apply", data=package("[General]\nnotchRadius=31\n"))
        self.assertEqual(self.visible(), before)

    def test_disk_full_during_commit_is_reverted(self):
        a = png(self.t / "a.png", color=(10, 20, 30))
        self.ok_h("apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=30\n', a))
        before = self.visible()
        b = png(self.t / "b.png", color=(200, 20, 30))
        # La imagen nueva SÍ se escribe (el tema cambia), la conf falla; al deshacer, la conf ya no falla.
        self.fail_writes(lambda p: p.name == "theme.conf.user", times=1)
        d = self.err_h("io", "apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=31\n', b))
        self.assertTrue(d["reverted"], d)
        self.assertNotIn("incomplete", d)
        self.assertEqual(self.visible(), before, "la imagen vieja vuelve; estado e historial como antes")

    def test_failed_undo_is_incomplete_and_the_next_operation_recovers(self):
        a = png(self.t / "a.png", color=(10, 20, 30))
        self.ok_h("apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=30\n', a))
        before = self.visible()
        cursor = self.state_doc()["cursor"]
        b = png(self.t / "b.png", color=(200, 20, 30))
        self.fail_writes(lambda p: p.name == "theme.conf.user")                  # siempre
        self.fail_writes(lambda p: p.name == "user.png", after=1)                # al deshacer
        d = self.err_h("io", "apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=31\n', b))
        self.assertTrue(d["incomplete"], d)
        self.assertTrue((self.state / "transaction.json").exists(), "el diario queda para la recuperación")
        self.assertEqual((self.theme / "backgrounds/user.png").read_bytes(), b, "a medias: imagen nueva, conf vieja")
        r = self.ok("probe")                        # otro proceso, sin fallos
        self.assertEqual(r["recovered"]["action"], "reverted")
        self.assertEqual(self.visible(), before)
        self.assertEqual(self.state_doc()["cursor"], cursor)

    def test_interrupted_commit_is_reverted_by_the_next_operation(self):
        self.apply_r(30)
        before = self.visible()
        self.fail_writes(lambda p: p.name == "theme.conf.user", exc=Crash)
        with self.assertRaises(Crash):
            self.run_h("apply", data=package("[General]\nnotchRadius=31\n"))
        self.assertTrue((self.state / "transaction.json").exists())
        r = self.ok("reset")                        # recupera y LUEGO hace su trabajo
        self.assertEqual(r["recovered"]["action"], "reverted")
        self.ok("rollback")
        self.assertEqual(self.radius(), 30, "tras recuperar, el historial sigue en orden: 30 → reset → 30")
        self.assertEqual(self.visible()["etc/sddm.conf"], before["etc/sddm.conf"])

    def test_interruption_after_the_commit_is_completed(self):
        self.apply_r(30)
        real = self.h.install_user_files

        def then_crash(files):
            real(files)
            raise Crash()
        self.h.install_user_files = then_crash
        with self.assertRaises(Crash):
            self.run_h("apply", data=package("[General]\nnotchRadius=31\n"))
        self.assertEqual(self.radius(), 31)
        r = self.ok("probe")
        self.assertEqual(r["recovered"]["action"], "completed")
        self.assertFalse((self.state / "transaction.json").exists())
        self.ok("rollback")
        self.assertEqual(self.radius(), 30, "el estado completado está en el historial")

    def test_journal_left_after_success_is_a_warning_not_an_error(self):
        self.apply_r(30)

        def stuck(real, path, missing_ok):
            raise OSError(errno.EIO, "Input/output error")
        with txn_unlink(self.h, stuck):
            d = self.apply_r(31)
        self.assertTrue(d["changed"] and d["warnings"], d)
        self.assertEqual(self.radius(), 31)
        r = self.ok_h("probe")
        self.assertEqual(r["recovered"]["action"], "completed")
        self.assertEqual(self.radius(), 31)

    def test_no_space_is_detected_before_writing(self):
        self.apply_r(30)
        before = self.visible()
        tiny = types.SimpleNamespace(f_bavail=1, f_frsize=4096)
        with mock.patch.object(self.h.os, "statvfs", return_value=tiny):
            d = self.err_h("io", "apply", data=package("[General]\nnotchRadius=31\n"))
        self.assertTrue(d["nospace"])
        self.assertEqual(self.visible(), before)

    @unittest.skipIf(os.geteuid() == 0, "como root no hay «permiso insuficiente» que simular")
    def test_read_only_theme_is_detected_before_writing(self):
        self.apply_r(30)
        before = self.visible()
        self.theme.chmod(0o555)
        try:
            d = self.err_h("io", "apply", data=package("[General]\nnotchRadius=31\n"))
        finally:
            self.theme.chmod(0o755)
        self.assertIn("sin permiso", d["error"])
        self.assertEqual(self.visible(), before)

    def test_failed_activation_check_is_reverted(self):
        before = self.visible()
        # Tras escribir, el tema efectivo no es Sumi (como si otro archivo leído después ganara): se repone.
        real = self.h.theme_selection
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            selection = real()
            return self.h.sddm_config.Selection("maya", "late", selection.directory) if calls["n"] > 1 else selection
        self.h.theme_selection = flaky
        d = self.err_h("io", "activate")
        self.assertTrue(d["reverted"])
        self.assertEqual(self.visible()["etc/sddm.conf"], before["etc/sddm.conf"])
        self.assertFalse((self.state / "transaction.json").exists())

    def test_concurrent_operations_one_wins(self):
        slow = self.t / "slow-greeter"
        slow.write_text("#!/bin/sh\nsleep 1.5\nexec " + str(self.t / "fake-greeter") + ' "$@"\n')
        slow.chmod(0o755)
        env = dict(self.env, SUMI_SDDM_HELPER_PROBE=str(slow))
        procs = [subprocess.Popen([sys.executable, "-I", "-B", str(HELPER), "apply"], stdin=subprocess.PIPE,
                                  stdout=subprocess.PIPE, env=env) for _ in range(2)]
        docs = [json.loads(p.communicate(package(f"[General]\nnotchRadius={20 + i}\n"), timeout=60)[0])
                for i, p in enumerate(procs)]
        codes = sorted("ok" if d["ok"] else d["code"] for d in docs)
        self.assertEqual(codes, ["busy", "ok"], docs)
        winner = 20 + next(i for i, d in enumerate(docs) if d["ok"])
        self.assertEqual(self.radius(), winner)
        self.assertEqual(len(self.backups()), 2)
        self.assertFalse((self.state / "transaction.json").exists())


class ChainedRollback(InProcess):
    """M2: A → B → C → D; rollback desde D: C, B, A y después «no hay estados anteriores» sin tocar nada."""

    def test_chain_and_end_of_history(self):
        (self.theme / "theme.conf.user").write_bytes(radius_conf(10))      # A: ya estaba aplicado
        for n in (20, 30, 40):                                              # B, C, D
            self.apply_r(n)
        snaps_before = self.backups()
        seen = []
        for _ in range(3):
            d = self.ok_h("rollback")
            seen.append(self.radius())
        self.assertEqual(seen, [30, 20, 10])
        self.assertFalse(d["canRollback"])
        self.assertEqual(self.backups(), snaps_before, "rollback no crea instantáneas")
        everything = self.everything()
        d = self.err_h("missing", "rollback")
        self.assertTrue(d["noHistory"])
        self.assertEqual(self.everything(), everything, "el cuarto no escribe nada")
        self.assertEqual(self.radius(), 10)

    def test_no_history_at_all_writes_nothing(self):
        self.err_h("missing", "rollback")
        self.assertFalse((self.state / "state.json").exists())
        self.assertEqual(self.backups(), [])

    def test_apply_after_rollback_starts_a_branch_and_keeps_later_states(self):
        ids = {n: self.apply_r(n)["snapshot"] for n in (20, 30, 40)}
        self.ok_h("rollback")
        self.ok_h("rollback")
        self.assertEqual(self.radius(), 20)
        x = self.apply_r(45)
        self.assertEqual(x["backup"], ids[20], "lo nuevo cuelga del estado al que se volvió")
        for n in (30, 40):
            self.assertIn(f"{ids[n]}.json", self.backups(), "los estados posteriores se conservan")
        self.ok_h("rollback")
        self.assertEqual(self.radius(), 20)
        self.ok_h("rollback")
        self.assertIsNone(self.radius())
        self.err_h("missing", "rollback")

    def test_damaged_previous_state_changes_nothing(self):
        first = self.apply_r(20)["snapshot"]
        self.apply_r(30)
        (self.state / "history" / f"{first}.json").write_text("{x")
        before = self.visible()
        d = self.err_h("io", "rollback")
        self.assertIn("dañado", d["error"])
        self.assertEqual(self.visible(), before)

    def test_missing_blob_changes_nothing(self):
        self.apply_r(20)
        self.apply_r(30)
        (self.state / "blobs" / ini_sha(radius_conf(20))).unlink()
        before = self.visible()
        self.err_h("io", "rollback")
        self.assertEqual(self.visible(), before)

    def test_newer_format_snapshot_changes_nothing(self):
        first = self.apply_r(20)["snapshot"]
        self.apply_r(30)
        f = self.state / "history" / f"{first}.json"
        m = json.loads(f.read_text())
        f.write_text(json.dumps({**m, "format": 99}))
        before = self.visible()
        d = self.err_h("io", "rollback")
        self.assertIn("más nueva", d["error"])
        self.assertEqual(self.visible(), before)

    def test_incompatible_previous_state_changes_nothing(self):
        # Una conf aplicada a mano con una clave que esta versión no conoce: queda en el historial, pero no se
        # repone sin pasar la validación de hoy.
        (self.theme / "theme.conf.user").write_text("[General]\noldKey=1\n")
        self.apply_r(30)
        before = self.visible()
        d = self.err_h("invalid", "rollback")
        self.assertIn("no es compatible", d["error"])
        self.assertEqual(self.visible(), before)

    def test_manual_change_is_kept_before_going_back(self):
        self.apply_r(20)
        (self.theme / "theme.conf.user").write_bytes(radius_conf(25))       # alguien lo cambió a mano
        self.ok_h("rollback")
        self.assertEqual(self.radius(), 20, "vuelve al último estado del helper")
        kinds = [json.loads((self.state / "history" / n).read_text())["kind"] for n in self.backups()]
        self.assertIn("external", kinds, "y lo hecho a mano queda guardado")

    def test_clock_going_backwards_keeps_the_order(self):
        for n, when in ((20, 2_000_000_000), (30, 900_000_000), (40, 1_500_000_000)):
            with mock.patch("time.time", return_value=float(when)):
                self.apply_r(n)
        seqs = [int(n[:10]) for n in self.backups()]
        self.assertEqual(seqs, sorted(seqs))
        self.assertEqual(len(set(seqs)), len(seqs))
        self.ok_h("rollback")
        self.assertEqual(self.radius(), 30)
        self.ok_h("rollback")
        self.assertEqual(self.radius(), 20)

    def test_identifier_collisions_never_overwrite(self):
        self.state.mkdir(parents=True, mode=0o700)
        h = self.h
        st = h.fresh_state()
        with mock.patch.object(h.secrets, "token_hex", return_value="abcdef"), \
                mock.patch("time.time", return_value=1_800_000_000.0), \
                mock.patch.object(h, "max_seq", return_value=0):
            (self.state / "history").mkdir(mode=0o700)
            taken = self.state / "history" / f"{1:010d}-{h.utc_stamp()}-apply-abcdef.json"
            taken.write_bytes(b"sentinel")
            sid = h.new_snapshot(st, "apply", None, files={})
        self.assertEqual(taken.read_bytes(), b"sentinel")
        self.assertTrue(sid.startswith(f"{2:010d}-"), sid)
        self.assertEqual(st["seq"], 2)
        st2 = h.fresh_state()                       # un estado con el contador atrás (p. ej. recién apartado)
        self.assertTrue(h.new_snapshot(st2, "apply", None, files={}).startswith(f"{3:010d}-"))

    def test_history_is_pruned_visibly_and_keeps_the_chain(self):
        self.h.HISTORY_KEEP = 4
        pruned = []
        for n in range(20, 30):
            pruned += self.apply_r(n).get("pruned", [])
        self.assertLessEqual(len(self.backups()), 4)
        self.assertTrue(pruned, "lo podado se informa")
        self.assertIn("prune", (self.state / "log").read_text())
        for n in (28, 27, 26):
            self.ok_h("rollback")
            self.assertEqual(self.radius(), n)
        used = {h for f in self.backups()
                for h in (json.loads((self.state / "history" / f).read_text())["files"] or {}).values()}
        self.assertEqual({p.name for p in (self.state / "blobs").iterdir()}, used, "sin bloques huérfanos")


def ini_sha(data: bytes) -> str:
    import hashlib
    return hashlib.sha256(data).hexdigest()


class OriginalSddmConf(InProcess):
    def test_original_is_kept_forever(self):
        self.ok_h("activate")
        original = self.state / "sddm.conf.original"
        self.assertEqual(original.read_bytes(), SDDM_CONF)
        self.ok_h("deactivate")
        conf = self.root / "etc/sddm.conf"
        conf.write_bytes(conf.read_bytes() + b"\n[Users]\nMaximumUid=60000\n")
        second = conf.read_bytes()
        self.ok_h("activate")
        self.h.HISTORY_KEEP = 3
        for n in range(20, 30):
            self.apply_r(n)
        self.assertEqual(original.read_bytes(), SDDM_CONF, "nunca se sobrescribe ni se poda")
        self.ok_h("deactivate")
        self.assertEqual(conf.read_bytes(), second, "la copia de la activación vigente sobrevive a la poda")
        self.assertEqual(self.state_doc()["originalSddmConf"]["sha256"], ini_sha(SDDM_CONF))


def legacy_dir(state: Path, name: str, kind: str, when: float, files: dict[str, bytes],
               sddm: bytes | None = None, corrupt: bool = False) -> None:
    """Un respaldo exactamente como lo escribía el helper hasta 0.6.5."""
    import hashlib
    d = state / "backups" / name
    d.mkdir(parents=True, mode=0o700)
    if corrupt:
        (d / "manifest.json").write_text("{corrupt")
        return
    m = {"kind": kind, "time": when, "files": {}, "sddmConf": None}
    for rel, data in files.items():
        (d / rel.replace("/", "__")).write_bytes(data)
        m["files"][rel] = {"name": rel.replace("/", "__"), "sha256": hashlib.sha256(data).hexdigest()}
    if sddm is not None:
        (d / "sddm.conf").write_bytes(sddm)
        m["sddmConf"] = hashlib.sha256(sddm).hexdigest()
    (d / "manifest.json").write_text(json.dumps(m, indent=1))


class LegacyMigration(Base):
    def tree(self, d: Path) -> dict:
        return {str(p.relative_to(d)): p.read_bytes() for p in sorted(d.rglob("*")) if p.is_file()}

    def test_migration_skips_nonfinite_and_out_of_range_times(self):
        self.state.mkdir(parents=True, mode=0o700)
        legacy_dir(self.state, "valid", "apply", 1000.0, {"theme.conf.user": radius_conf(20)})
        for name, value in (("nan", float("nan")), ("overflow", 10 ** 400), ("range", 1e25)):
            legacy_dir(self.state, name, "apply", value, {})
        before = self.tree(self.state / "backups")
        self.ok("reset")
        doc = json.loads((self.state / "state.json").read_text())["migrated"]
        self.assertEqual(doc["imported"], ["valid"])
        self.assertEqual(set(doc["skipped"]), {"nan", "overflow", "range"})
        self.assertEqual(self.tree(self.state / "backups"), before)
        self.ok("rollback")
        self.assertEqual((self.theme / "theme.conf.user").read_bytes(), radius_conf(20))

    def test_future_state_cannot_be_replaced_via_explicit_recovery(self):
        self.state.mkdir(parents=True, mode=0o700)
        state_file = self.state / "state.json"
        future = b'{"format": 3, "newField": true}\n'
        state_file.write_bytes(future)
        before = (self.root / "etc/sddm.conf").read_bytes()
        self.err("invalid", "deactivate", "orbital")
        self.assertEqual(state_file.read_bytes(), future)
        self.assertEqual((self.root / "etc/sddm.conf").read_bytes(), before)
        self.assertFalse(list(self.state.glob("state.json.damaged*")))

    def test_backups_from_065_become_the_initial_chain(self):
        import hashlib
        st = self.state
        st.mkdir(parents=True, mode=0o700)
        active = SDDM_CONF.replace(b"Current=orbital", b"Current=sumi")
        # Los nombres llevan la hora LOCAL (un cambio de hora los desordena); el orden real es su `time`.
        legacy_dir(st, "20261123-030000-apply-aaaaaa", "apply", 1000.0, {})
        legacy_dir(st, "20261123-020500-apply-bbbbbb", "apply", 2000.0, {"theme.conf.user": radius_conf(20)})
        legacy_dir(st, "20261123-021000-activate-cccccc", "activate", 2500.0, {}, sddm=SDDM_CONF)
        legacy_dir(st, "20261123-022000-apply-dddddd", "apply", 2600.0, {}, corrupt=True)
        (self.theme / "theme.conf.user").write_bytes(radius_conf(30))
        (self.root / "etc/sddm.conf").write_bytes(active)
        (st / "state.json").write_text(json.dumps({
            "previousTheme": "orbital", "previousInFile": "orbital",
            "activatedConf": hashlib.sha256(active).hexdigest(),
            "activateBackup": "20261123-021000-activate-cccccc", "lastChange": {"verb": "apply", "time": 2600.0}}))
        legacy = self.tree(st / "backups")
        d = self.ok("rollback")
        self.assertEqual(int(ini.parse((self.theme / "theme.conf.user").read_text())["notchRadius"]), 20)
        doc = json.loads((st / "state.json").read_text())
        self.assertEqual(doc["format"], 2)
        self.assertEqual(sorted(doc["migrated"]["imported"]), sorted(["20261123-030000-apply-aaaaaa",
                         "20261123-020500-apply-bbbbbb", "20261123-021000-activate-cccccc"]))
        self.assertEqual(doc["migrated"]["skipped"], ["20261123-022000-apply-dddddd"])
        self.assertTrue(d["canRollback"])
        self.ok("rollback")
        self.assertFalse((self.theme / "theme.conf.user").exists(), "el respaldo más antiguo: el tema vacío")
        self.err("missing", "rollback")
        self.assertEqual(self.tree(st / "backups"), legacy, "backups/ no se toca")
        self.assertEqual((st / "sddm.conf.original").read_bytes(), SDDM_CONF)
        self.ok("deactivate")
        self.assertEqual((self.root / "etc/sddm.conf").read_bytes(), SDDM_CONF, "reposición exacta con lo migrado")

    @unittest.skipUnless(shutil.which("git") and subprocess.run(
        ["git", "-C", str(ROOT), "cat-file", "-e", "83c2467:system/sumi-sddm-helper"],
        capture_output=True).returncode == 0, "sin el helper de 0.6.5 en git")
    def test_state_written_by_the_065_helper(self):
        old = self.t / "old"
        (old / "system").mkdir(parents=True)
        src = subprocess.run(["git", "-C", str(ROOT), "show", "83c2467:system/sumi-sddm-helper"],
                             capture_output=True, check=True).stdout
        (old / "system" / "sumi-sddm-helper").write_bytes(src)
        (old / "tools").symlink_to(ROOT / "tools")
        (old / "schema").symlink_to(ROOT / "schema")

        def run(helper, *args, data=b""):
            p = subprocess.run([sys.executable, "-I", "-B", str(helper), *args], input=data, capture_output=True,
                               env=self.env, timeout=120)
            return json.loads(p.stdout.decode().strip().splitlines()[-1])
        old_helper = old / "system" / "sumi-sddm-helper"
        for n in (20, 30):
            self.assertTrue(run(old_helper, "apply", data=package(f"[General]\nnotchRadius={n}\n"))["ok"])
        self.assertTrue(run(old_helper, "activate")["ok"])
        legacy = self.tree(self.state / "backups")
        radius = lambda: int(ini.parse((self.theme / "theme.conf.user").read_text())["notchRadius"])  # noqa: E731
        self.assertTrue(run(HELPER, "rollback")["ok"])
        self.assertEqual(radius(), 20)
        self.assertTrue(run(HELPER, "rollback")["ok"])
        self.assertFalse((self.theme / "theme.conf.user").exists())
        self.assertEqual(run(HELPER, "rollback")["code"], "missing")
        self.assertTrue(run(HELPER, "deactivate")["ok"])
        self.assertEqual((self.root / "etc/sddm.conf").read_bytes(), SDDM_CONF)
        self.assertEqual(self.tree(self.state / "backups"), legacy)


class CliErrors(CliBase):
    def fake_pkexec(self, name: str, stderr: str, rc: int) -> str:
        f = self.t / "bin" / name
        f.write_text(f"#!/bin/sh\necho '{stderr}' >&2\nexit {rc}\n")
        f.chmod(0o755)
        return str(f)

    def test_pkexec_outcomes_are_told_apart(self):
        cases = [
            ("noagent", "Error executing command as another user: No authentication agent found.", 127,
             "denied", "noAgent"),
            ("notauth", "Error executing command as another user: Not authorized", 127, "denied", "notAuthorized"),
            ("cancel", "", 126, "denied", "cancelled"),
            ("other", "Error executing command as another user: Unknown failure", 127, "io", "exec"),
        ]
        for name, stderr, rc, code, reason in cases:
            with self.subTest(name=name):
                env = dict(self.env, SUMI_SDDM_PKEXEC=self.fake_pkexec(name, stderr, rc))
                d = self.cli("system", "apply", env=env, rc=1)
                self.assertEqual((d["code"], d["reason"]), (code, reason), d)
                if reason != "exec":
                    self.assertIn("nothing changed", d["message"])
                else:
                    self.assertEqual(d["outcome"], "unknown")
                if reason == "notAuthorized":     # H1: ni «falló» ni «canceló», porque pkexec no lo distingue
                    self.assertEqual(d["message"], "Authentication was cancelled or not granted; nothing changed")
                    self.assertNotIn("failed", d["message"].lower())
        self.assertEqual(self.user_files(), {})

    def test_status_reports_the_system_with_a_broken_user_config(self):
        cfg = self.home / "cfg" / "sumi-sddm"
        cfg.mkdir(parents=True)
        (cfg / "theme.conf.user").write_text("[Other]\nx=1\n")
        d = self.cli("system", "status")
        self.assertEqual((d["installed"], d["activeTheme"], d["inSync"]), (True, "orbital", None))
        self.assertEqual(d["configError"]["code"], "invalid")
        self.assertIn("only the [General] section", d["configError"]["message"])

    def test_status_does_not_claim_sync_if_applied_files_cannot_be_read(self):
        (self.theme / "theme.conf.user").symlink_to(self.t / "missing")
        d = self.cli("system", "status")
        self.assertTrue(d["appliedError"])
        self.assertIsNone(d["inSync"])
        self.assertNotIn("configError", d)

    def test_exit_without_json_is_an_unknown_mutation_result(self):
        env = dict(self.env, SUMI_SDDM_PKEXEC=self.fake_pkexec("bad-answer", "", 1))
        d = self.cli("system", "apply", env=env, rc=1)
        self.assertEqual((d["code"], d["outcome"]), ("io", "unknown"))

    def test_helper_outcomes_get_specific_english(self):
        for field, words in (("incomplete", "interrupted"), ("reverted", "put back"), ("noHistory", "no earlier")):
            with self.subTest(field=field):
                f = self.t / "bin" / f"pkexec-{field}"
                f.write_text("#!/bin/sh\necho '{\"ok\": false, \"api\": 1, \"code\": \"io\", \"error\": \"x\", "
                             f"\"{field}\": true}}'\nexit 1\n")
                f.chmod(0o755)
                d = self.cli("system", "rollback", env=dict(self.env, SUMI_SDDM_PKEXEC=str(f)), rc=1)
                self.assertIn(words, d["message"])
                self.assertTrue(d[field])



# ── Bloque 1.1 (2026-11-29): durabilidad, recuperación repetida, presupuesto, salida y timeout ─────────────────────
class Durability(InProcess):
    def spy(self):
        """Registra, en orden, cada fsync de directorio y el borrado del diario."""
        events: list = []
        h = self.h
        real_fsync = h.fsync_dir

        def fsync(d):
            events.append(("fsync", Path(d)))
            real_fsync(d)
        h.fsync_dir = fsync

        def record(real, path, missing_ok):
            events.append(("txn-unlink", None))
            return real(path, missing_ok=missing_ok)
        self._spy = txn_unlink(h, record)
        self._spy.__enter__()
        self.addCleanup(self._spy.__exit__, None, None, None)
        return events

    def test_removed_files_are_durable_before_the_journal_goes(self):
        a = png(self.t / "a.png")
        self.ok_h("apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=30\n', a))
        events = self.spy()
        self.apply_r(31)                                        # sin imagen: user.png se borra del tema
        self.assertFalse((self.theme / "backgrounds/user.png").exists())
        bg = events.index(("fsync", self.theme / "backgrounds"))
        self.assertLess(bg, events.index(("txn-unlink", None)), events)

    def test_new_directories_are_made_durable(self):
        events = self.spy()
        self.apply_r(30)
        dirs = [d for kind, d in events if kind == "fsync"]
        self.assertIn(self.state.parent, dirs, "la entrada de /var/lib/sumi-sddm en /var/lib")
        self.assertIn(self.state, dirs, "las de history/ y blobs/ en el estado")
        self.assertLess(dirs.index(self.state.parent), dirs.index(self.state))


class RecoveryAgain(InProcess):
    """La recuperación también puede cortarse: repetirla da el mismo resultado."""

    def partial(self):
        a = png(self.t / "a.png", color=(10, 20, 30))
        self.ok_h("apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=30\n', a))
        before = self.visible()
        b = png(self.t / "b.png", color=(200, 20, 30))
        self.fail_writes(lambda p: p.name == "theme.conf.user", exc=Crash)
        with self.assertRaises(Crash):
            self.run_h("apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=31\n', b))
        self.assertEqual((self.theme / "backgrounds/user.png").read_bytes(), b, "a medias")
        return before

    def test_recovery_cut_while_restoring_then_repeated(self):
        before = self.partial()
        h2 = self.fresh()
        self.fail_writes(lambda p: p.name == "user.png", exc=Crash, h=h2)
        with self.assertRaises(Crash):
            self.run_h("probe", h=h2)
        self.assertTrue((self.state / "transaction.json").exists())
        r = self.ok("probe")
        self.assertEqual(r["recovered"]["action"], "reverted")
        self.assertEqual(self.visible(), before)

    def test_recovery_cut_after_saving_the_state_then_repeated(self):
        before = self.partial()
        h2 = self.fresh()

        def cut(created):
            raise Crash()
        h2.discard_txn = cut
        with self.assertRaises(Crash):
            self.run_h("probe", h=h2)
        r = self.ok("probe")
        self.assertEqual(r["recovered"]["action"], "reverted")
        self.assertEqual(self.visible(), before, "y la instantánea creada por el apply cortado ya no está")

    def test_corrupt_journal_with_a_partial_theme(self):
        self.partial()
        (self.state / "transaction.json").write_text("{x")
        d = self.ok("apply", data=package("[General]\nnotchRadius=40\n"))
        self.assertEqual(d["recovered"]["action"], "quarantined")
        self.assertEqual(self.radius(), 40)
        kinds = [json.loads((self.state / "history" / n).read_text())["kind"] for n in self.backups()]
        self.assertIn("external", kinds, "el tema a medias quedó guardado tal cual, no se perdió")

    def test_journal_with_an_invalid_state_is_quarantined(self):
        self.partial()
        f = self.state / "transaction.json"
        txn = json.loads(f.read_text())
        txn["stateAfter"] = {"format": "x"}
        f.write_text(json.dumps(txn))
        self.assertEqual(self.ok("probe")["recovered"]["action"], "quarantined")

    def test_recovery_never_writes_into_an_unsafe_theme(self):
        self.partial()
        theme_now = {p.name: p.read_bytes() for p in self.theme.rglob("user*")}
        self.theme.chmod(0o775)
        try:
            d = self.err("io", "probe")            # el verbo falla por el tema; la recuperación no lo tocó
        finally:
            self.theme.chmod(0o755)
        self.assertEqual(d["recovered"]["action"], "kept")
        self.assertEqual({p.name: p.read_bytes() for p in self.theme.rglob("user*")}, theme_now)
        self.assertFalse((self.state / "transaction.json").exists())
        self.ok("deactivate", "orbital")           # la vía de recuperación sigue disponible

    def test_temporaries_left_by_a_cut_are_swept(self):
        self.apply_r(30)
        leftovers = [self.theme / ".theme.conf.user.abc123.sumi-tmp", self.state / ".state.json.x1.sumi-tmp",
                     self.state / "history" / ".0000000009-x.json.y.sumi-tmp",
                     self.root / "etc/.sddm.conf.abc123.sumi-tmp"]
        (self.state / "work").mkdir(exist_ok=True, mode=0o700)
        leftovers.append(self.state / "work" / "incoming-zz")
        for f in leftovers:
            f.write_text("half")
        kept = [self.theme / "notes.sumi-tmp", self.theme / ".metadata.desktop.abc123.sumi-tmp",
                self.root / "etc/.unrelated.conf.abc123.sumi-tmp"]
        for f in kept:
            f.write_text("x")
        self.ok("probe")
        self.assertEqual([f for f in leftovers if f.exists()], [])
        self.assertEqual([f.read_text() for f in kept], ["x"] * len(kept))
        self.assertIn(" sweep 5", (self.state / "log").read_text())

    def test_interrupted_baseline_is_not_duplicated(self):
        real = self.h.save_state
        calls = {"n": 0}

        def cut(st):
            calls["n"] += 1
            if calls["n"] == 1:                    # el de ensure_current, tras escribir la instantánea
                raise Crash()
            real(st)
        self.h.save_state = cut
        with self.assertRaises(Crash):
            self.apply_r(30)
        self.ok("apply", data=package("[General]\nnotchRadius=30\n"))
        kinds = [json.loads((self.state / "history" / n).read_text())["kind"] for n in self.backups()]
        self.assertEqual(kinds.count("baseline"), 1, kinds)

    def test_interrupted_migration_is_not_duplicated(self):
        self.state.mkdir(parents=True, mode=0o700)
        legacy_dir(self.state, "20261123-020000-apply-aaaaaa", "apply", 1000.0, {})
        legacy_dir(self.state, "20261123-020100-apply-bbbbbb", "apply", 2000.0, {"theme.conf.user": radius_conf(20)})
        legacy_dir(self.state, "20261123-020200-activate-cccccc", "activate", 2500.0, {}, sddm=SDDM_CONF)
        (self.state / "state.json").write_text(json.dumps({"previousTheme": "orbital"}))
        (self.theme / "theme.conf.user").write_bytes(radius_conf(30))
        real = self.h.new_snapshot
        calls = {"n": 0}

        def cut(*a, **k):
            calls["n"] += 1
            if calls["n"] == 2:
                raise Crash()
            return real(*a, **k)
        self.h.new_snapshot = cut
        with self.assertRaises(Crash):
            self.run_h("rollback")
        self.assertIsNone(json.loads((self.state / "state.json").read_text()).get("format"), "sin migrar aún")
        self.ok("rollback")
        origins = [json.loads((self.state / "history" / n).read_text()).get("origin") for n in self.backups()]
        legacy = [o for o in origins if o]
        self.assertEqual(sorted(legacy), sorted(set(legacy)), "ninguna importación repetida")
        self.assertEqual(len(legacy), 3)
        self.assertEqual(self.radius(), 20)


class StorageBudget(InProcess):
    def img(self, i: int) -> bytes:
        return png(self.t / f"i{i}.png", color=(i * 20 % 256, 40, 90))

    def blob_bytes(self) -> int:
        return sum(p.stat().st_size for p in (self.state / "blobs").iterdir())

    def test_budget_counts_unique_blocks(self):
        images = [self.img(i) for i in range(1, 6)]
        # El tamaño de los PNG depende de zlib. Calcula el presupuesto con los bytes reales.
        self.h.HISTORY_BUDGET = sum(map(len, images)) - min(map(len, images))
        pruned = []
        for i, img in enumerate(images, 1):        # cinco wallpapers distintos: no caben
            pruned += self.ok_h("apply", data=package(
                f'[General]\nbackground="backgrounds/user.png"\nnotchRadius={20 + i}\n', img)).get("pruned", [])
        self.assertTrue(pruned)
        self.assertLessEqual(self.blob_bytes(), self.h.HISTORY_BUDGET)
        self.assertEqual(self.radius(), 25, "el estado activo nunca se poda")
        n = len(self.backups())
        same = images[-1]
        self.h.HISTORY_BUDGET = self.blob_bytes() + 6 * (self.theme / "theme.conf.user").stat().st_size
        for r in range(30, 36):                     # el mismo wallpaper seis veces: cuenta una
            d = self.ok_h("apply", data=package(f'[General]\nbackground="backgrounds/user.png"\nnotchRadius={r}\n',
                                                same))
        self.assertEqual(len(self.backups()), n + 6, "el wallpaper compartido no añade bytes")
        self.assertNotIn("warnings", d)

    def test_protected_data_over_budget_is_reported_not_deleted(self):
        self.ok_h("activate")
        conf = (self.root / "etc/sddm.conf").read_bytes()
        self.h.HISTORY_BUDGET = 1
        d = self.ok_h("apply", data=package('[General]\nbackground="backgrounds/user.png"\nnotchRadius=30\n',
                                            self.img(1)))
        self.assertTrue(any("budget" in w for w in d["warnings"]), d)
        self.assertEqual(self.radius(), 30)
        self.assertTrue((self.state / "sddm.conf.original").exists())
        self.ok_h("deactivate")
        self.assertEqual((self.root / "etc/sddm.conf").read_bytes(), SDDM_CONF, "activateBlob protegido")
        self.assertNotEqual(conf, SDDM_CONF)

    def test_nothing_is_pruned_while_a_transaction_is_pending(self):
        for n in (20, 21, 22):
            self.apply_r(n)
        self.h.HISTORY_KEEP = 2
        failures = {"left": 1}

        def once(real, path, missing_ok):
            if failures["left"]:
                failures["left"] -= 1
                raise OSError(errno.EIO, "Input/output error")
            return real(path, missing_ok=missing_ok)
        n_before = len(self.backups())
        with txn_unlink(self.h, once):
            d = self.apply_r(23)                    # el diario no se pudo borrar: queda pendiente
        self.assertNotIn("pruned", d)
        self.assertTrue(any("not pruned" in w for w in d["warnings"]), d)
        self.assertEqual(len(self.backups()), n_before + 1)
        d = self.apply_r(24)                        # recupera (completed) y entonces sí poda
        self.assertEqual(d["recovered"]["action"], "completed")
        self.assertTrue(d["pruned"])
        self.assertLessEqual(len(self.backups()), 2)


class OutputFailure(InProcess):
    def test_a_closed_pipe_does_not_turn_success_into_error(self):
        stdin = types.SimpleNamespace(buffer=io.BytesIO(package("[General]\nnotchRadius=30\n")))
        with mock.patch.object(sys, "stdin", stdin), contextlib.redirect_stdout(ClosedPipe()), \
                contextlib.redirect_stderr(io.StringIO()):
            rc = self.h.main(["apply"])
        self.assertEqual(rc, 0)
        self.assertEqual(self.radius(), 30)
        log = (self.state / "log").read_text()
        self.assertIn(" apply ok", log)
        self.assertNotIn("error", log)


def load_cli():
    name = f"sumi_cli_{next(_counter)}"
    loader = importlib.machinery.SourceFileLoader(name, str(CLI))
    mod = importlib.util.module_from_spec(importlib.util.spec_from_loader(name, loader))
    loader.exec_module(mod)
    return mod


class CliTimeout(unittest.TestCase):
    """Lo que pasa cuando el helper tarda más que el plazo de la CLI."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        self.cli = load_cli()

    def tearDown(self):
        self.cli = None
        import gc
        gc.collect()
        self.tmp.cleanup()

    def script(self, name: str, body: str) -> str:
        f = self.t / name
        f.write_text("#!/bin/sh\n" + body)
        f.chmod(0o755)
        return str(f)

    def test_stoppable_launcher_means_not_started(self):
        launcher = self.script("pkexec", "sleep 30\n")
        start = time.monotonic()
        with self.assertRaises(self.cli.ConfigError) as cm:
            self.cli.run_helper([launcher, "helper", "apply"], b"", timeout=1, launcher=launcher)
        self.assertEqual((cm.exception.code, cm.exception.extra["outcome"]), ("timeout", "notStarted"))
        self.assertIn("nothing changed", cm.exception.english())
        self.assertLess(time.monotonic() - start, 10)

    def test_helper_already_root_is_waited_for(self):
        launcher = self.script("pkexec", "sleep 2\necho '{\"ok\": true, \"api\": 1, \"changed\": true}'\n")
        with mock.patch.object(subprocess.Popen, "kill", side_effect=PermissionError(errno.EPERM, "EPERM")):
            doc, rc, _ = self.cli.run_helper([launcher], b"", timeout=1, launcher=launcher, grace=20)
        self.assertEqual((rc, doc["ok"], doc["changed"]), (0, True, True), "la respuesta cierta, no «timeout»")

    def test_helper_exiting_while_cancelled_keeps_confirmed_reply(self):
        launcher = "/usr/bin/pkexec"
        argv = [launcher, "helper", "apply"]
        proc = mock.Mock(returncode=0)
        proc.communicate.side_effect = [subprocess.TimeoutExpired(argv, 1),
                                        (b'{"ok": true, "api": 1, "changed": true}', b"")]
        proc.wait.return_value = 0
        with mock.patch.object(subprocess, "Popen", return_value=proc):
            doc, rc, _ = self.cli.run_helper(argv, timeout=1, launcher=launcher)
        self.assertEqual((rc, doc["ok"], doc["changed"]), (0, True, True))

    def test_helper_still_running_is_unknown_not_failed(self):
        launcher = self.script("pkexec", "sleep 4\n")
        with mock.patch.object(subprocess.Popen, "kill", side_effect=PermissionError(errno.EPERM, "EPERM")):
            with self.assertRaises(self.cli.ConfigError) as cm:
                self.cli.run_helper([launcher], b"", timeout=1, launcher=launcher, grace=1)
        e = cm.exception
        self.assertEqual((e.code, e.extra["outcome"], e.extra["helperRunning"]), ("timeout", "unknown", True))
        self.assertNotIn("nothing changed", e.english())



# ── Bloque 1.3 (H4): /etc/sddm.conf inexistente, vacío o con contenido ─────────────────────────────────────────────
class OriginalAbsence(InProcess):
    """`deactivate` repone el estado original: sin archivo, archivo vacío o el contenido exacto."""

    def conf(self) -> Path:
        return self.root / "etc/sddm.conf"

    def state_now(self) -> dict:
        return json.loads((self.state / "state.json").read_text())

    def test_absent_original_comes_back_absent(self):
        self.conf().unlink()
        d = self.ok_h("activate")
        self.assertEqual(d["activeTheme"], "sumi")
        self.assertTrue(self.conf().exists())
        st = self.state_now()
        self.assertIs(st["activateExisted"], False)
        self.assertIs(st["originalSddmConf"]["existed"], False)
        d = self.ok_h("deactivate")
        self.assertFalse(self.conf().exists(), "no había archivo: tampoco queda uno vacío")
        self.assertEqual(d["activeTheme"], "orbital", "decide otra vez conf.d")
        self.assertNotIn("activateExisted", self.state_now())

    def test_empty_original_stays_an_empty_file(self):
        self.conf().write_bytes(b"")
        self.ok_h("activate")
        self.assertIs(self.state_now()["activateExisted"], True)
        self.ok_h("deactivate")
        self.assertTrue(self.conf().exists())
        self.assertEqual(self.conf().read_bytes(), b"")

    def test_content_original_is_byte_exact(self):
        self.ok_h("activate")
        self.assertIs(self.state_now()["originalSddmConf"]["existed"], True)
        self.ok_h("deactivate")
        self.assertEqual(self.conf().read_bytes(), SDDM_CONF)

    def test_theme_header_at_end_without_line_break(self):
        original = b"[General]\n# keep\n[Theme] # end"
        self.conf().write_bytes(original)
        self.assertEqual(self.ok_h("activate")["activeTheme"], "sumi")
        self.assertEqual(self.conf().read_bytes(), original + b"\nCurrent=sumi\n")
        self.ok_h("deactivate")
        self.assertEqual(self.conf().read_bytes(), original)

    def test_ambiguous_state_keeps_the_compatible_behaviour(self):
        # Un estado de antes del bloque 1.3 (o migrado de 0.6.5): copia vacía y sin `activateExisted`. Una copia vacía
        # no prueba que no hubiera archivo: se repone un archivo vacío, como hasta ahora.
        self.conf().unlink()
        self.ok_h("activate")
        f = self.state / "state.json"
        st = json.loads(f.read_text())
        st.pop("activateExisted")
        f.write_text(json.dumps(st))
        self.ok_h("deactivate")
        self.assertTrue(self.conf().exists())
        self.assertEqual(self.conf().read_bytes(), b"")

    def test_failed_activation_from_absent_removes_the_created_file(self):
        self.conf().unlink()
        real = self.h.theme_selection
        calls = {"n": 0}

        def flaky():
            calls["n"] += 1
            selection = real()
            return self.h.sddm_config.Selection("maya", "x", selection.directory) if calls["n"] > 1 else selection
        self.h.theme_selection = flaky
        d = self.err_h("io", "activate")
        self.assertTrue(d["reverted"])
        self.assertFalse(self.conf().exists(), "se repone la ausencia")
        self.assertFalse((self.state / "transaction.json").exists())

    def test_cut_while_restoring_absence_before_the_unlink(self):
        self.conf().unlink()
        self.ok_h("activate")
        activated = self.conf().read_bytes()
        cursor_state = self.state_now()

        def cut():
            raise Crash()
        self.h.remove_conf = cut
        with self.assertRaises(Crash):
            self.run_h("deactivate")
        self.assertEqual(self.conf().read_bytes(), activated)
        r = self.ok("probe")
        self.assertEqual(r["recovered"]["action"], "reverted")
        self.assertEqual(self.state_now()["activateExisted"], False)
        self.assertEqual(self.state_now()["activatedConf"], cursor_state["activatedConf"])
        self.ok("deactivate")
        self.assertFalse(self.conf().exists())

    def test_cut_after_the_unlink_is_completed(self):
        self.conf().unlink()
        self.ok_h("activate")
        real = self.h.remove_conf

        def unlink_then_cut():
            real()
            raise Crash()
        self.h.remove_conf = unlink_then_cut
        with self.assertRaises(Crash):
            self.run_h("deactivate")
        self.assertFalse(self.conf().exists())
        txn = json.loads((self.state / "transaction.json").read_text())
        self.assertEqual(txn["sddmConf"]["after"], "absent")
        r = self.ok("probe")
        self.assertEqual(r["recovered"]["action"], "completed")
        self.assertNotIn("activateExisted", self.state_now())
        self.assertFalse(self.conf().exists())

    def test_cut_after_creating_from_absent_is_completed(self):
        self.conf().unlink()
        real = self.h.put_conf

        def write_then_cut(data, like):
            real(data, like)
            raise Crash()
        self.h.put_conf = write_then_cut
        with self.assertRaises(Crash):
            self.run_h("activate")
        txn = json.loads((self.state / "transaction.json").read_text())
        self.assertEqual(txn["sddmConf"]["before"], "absent")
        r = self.ok("probe")
        self.assertEqual(r["recovered"]["action"], "completed")
        self.ok("deactivate")
        self.assertFalse(self.conf().exists())

    def test_symlinked_conf_is_never_removed(self):
        self.conf().unlink()
        self.ok_h("activate")
        real = self.t / "real.conf"
        real.write_bytes(self.conf().read_bytes())
        self.conf().unlink()
        self.conf().symlink_to(real)
        self.err_h("io", "deactivate")
        self.assertTrue(self.conf().is_symlink())
        self.assertTrue(real.exists())



# ── Fase D (M3): el avatar de otro usuario no puede bloquear la administración ─────────────────────────────────────
AVATAR_GREETER = r"""#!/usr/bin/env python3
# Greeter falso que, como el real con un .face.icon ilegible o corrupto, avisa desde Avatar.qml y llega a ready.
import sys
sys.path.insert(0, %(tools)r)
from pathlib import Path
from sumiconf import Schema, ini, probe
theme = Path(sys.argv[sys.argv.index("--theme") + 1])
conf = theme / "theme.conf.user"
n = probe.expected_custom(Schema.load(), ini.parse(conf.read_text()) if conf.exists() else {})
uri = theme.as_uri()
print(f"{uri}/components/Avatar.qml:66:5: QML Image: Cannot open: file:///home/otro/.face.icon", flush=True)
print(f"{uri}/components/Avatar.qml:66:5: QML Image: Error decoding: file:///var/lib/AccountsService/icons/otro: "
      "Unable to read image data", flush=True)
print("qml: sumi-sddm: ready users=2 sessions=1 primary=true clock=24h custom=%%d" %% n, flush=True)
"""


class AvatarWarnings(Base):
    def setUp(self):
        super().setUp()
        g = self.t / "avatar-greeter"
        g.write_text(AVATAR_GREETER % {"tools": str(ROOT / "tools")})
        g.chmod(0o755)
        self.avatar_env = dict(self.env, SUMI_SDDM_HELPER_PROBE=str(g))

    def test_unloadable_avatars_do_not_block_apply_or_activate(self):
        d = self.ok("apply", data=package("[General]\nnotchRadius=30\n"), env=self.avatar_env)
        self.assertTrue(d["probe"]["ok"])
        self.assertEqual(d["probe"]["avatarWarnings"], 2)
        self.assertNotIn("otro", json.dumps(d["probe"]), "sin rutas: dirían de quién es cada avatar")
        self.assertTrue(self.ok("activate", env=self.avatar_env)["changed"])
        self.assertTrue(self.ok("rollback", env=self.avatar_env)["changed"])

    def test_judge_keeps_real_problems(self):
        from sumiconf import probe
        uri = "file:///run/stage/sumi"
        ready = "qml: sumi-sddm: ready users=2 sessions=1 primary=true clock=24h custom=0"
        avatar = f"{uri}/components/Avatar.qml:66:5: QML Image: Cannot open: file:///home/x/.face.icon"
        ok, problems, _ = probe.judge([avatar, ready], uri, 0)
        self.assertEqual((ok, problems), (True, []))
        self.assertEqual(probe.avatar_warnings([avatar, ready], uri), 1)
        for bad in (f"{uri}/components/Background.qml:107:5: QML Image: Cannot open: file:///usr/share/x.png",
                    f"{uri}/components/Avatar.qml:20: TypeError: Cannot read property 'x' of null",
                    f"{uri}/components/Greeter.qml:3: module \"QtQuick.Effects\" is not installed",
                    "file:///elsewhere/components/Avatar.qml:66:5: QML Image: Cannot open: file:///y"):
            with self.subTest(bad=bad[:60]):
                ok, problems, _ = probe.judge([avatar, bad, ready], uri, 0)
                self.assertFalse(ok)
                self.assertEqual(problems, [bad])
        ok, problems, _ = probe.judge([avatar], uri, 0)
        self.assertFalse(ok, "sin ready sigue siendo un fallo aunque sólo haya avisos de avatar")

    def test_judge_ignores_virtual_keyboard_noise(self):
        """Fase D.1: lo que Qt registra al cargar su teclado virtual (no es del tema) no bloquea la prueba previa."""
        from sumiconf import probe
        uri = "file:///run/stage/sumi"
        ready = "qml: sumi-sddm: ready users=2 sessions=1 primary=true clock=24h custom=0"
        noise = ["qt.qml.propertyCache.append: Member contentWidth of the object PopupList_QMLTYPE_56 overrides a member "
                 "of the base object. Consider renaming it or adding final or override specifier",
                 "qt.virtualkeyboard.hunspell: Hunspell dictionary is missing for \"en_US\". Search paths "
                 "QList(\"/usr/share/qt6/qtvirtualkeyboard/hunspell\", \"/usr/share/hunspell\")"]
        self.assertEqual(probe.judge(noise + [ready], uri, 0)[:2], (True, []))
        # Pero un fallo del propio archivo del teclado sí cuenta.
        bad = f"{uri}/components/VirtualKeyboard.qml:31: TypeError: Cannot read property 'visible' of null"
        self.assertFalse(probe.judge(noise + [bad, ready], uri, 0)[0])


if __name__ == "__main__":
    unittest.main()
