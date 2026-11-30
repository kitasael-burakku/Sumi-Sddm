"""`sumi-sddm avatar` con un AccountsService falso (busctl falso): validación, recorte con Qt, límites y errores.
No toca la cuenta real.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import zlib
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "tools" / "sumi-sddm"
sys.path.insert(0, str(ROOT / "tools"))

FAKE_BUSCTL = r'''#!/usr/bin/env python3
# AccountsService falso: guarda IconFile en STATE y copia el icono a ICONS, como el de verdad.
import json, os, shutil, sys, time
from pathlib import Path
state, icons = os.environ["FAKE_ACCOUNTS_STATE"], os.environ["FAKE_ACCOUNTS_ICONS"]
args = [a for a in sys.argv[1:] if not a.startswith("--")]
job = os.environ.get("FAKE_AVATAR_JOB")
if job:
    state += "-" + job
    icons = icons + "/" + job
    Path(icons).mkdir(exist_ok=True)
st = json.load(open(state)) if os.path.exists(state) else {"IconFile": os.environ["HOME"] + "/.face"}
if os.environ.get("FAKE_ACCOUNTS_DOWN"):
    print("Failed to activate service 'org.freedesktop.Accounts': timed out", file=sys.stderr); sys.exit(1)
if args[0] == "call" and args[4] == "FindUserByName":
    print(json.dumps({"type": "o", "data": ["/org/freedesktop/Accounts/User1000"]}))
elif args[0] == "get-property":
    print(json.dumps({"type": "s", "data": st["IconFile"]}))
elif args[0] == "call" and args[4] == "SetIconFile":
    src = args[6]
    if os.environ.get("FAKE_ACCOUNTS_REJECT"):
        print("Call failed: denied", file=sys.stderr); sys.exit(1)
    if job:
        ready = Path(state + ".ready")
        ready.write_text(src)
        if job == "hold":
            time.sleep(25)
        else:
            deadline = time.monotonic() + 15
            while len(list(ready.parent.glob("accounts.json-*.ready"))) < 2:
                if time.monotonic() > deadline:
                    sys.exit("timed out waiting for both requests")
                time.sleep(0.01)
        Path(state + ".mode").write_text(f"{os.stat(src).st_mode & 0o777:o} {os.stat(Path(src).parent).st_mode & 0o777:o}")
    if src == "":
        st["IconFile"] = os.environ["HOME"] + "/.face"
        if os.path.exists(icons + "/me"): os.unlink(icons + "/me")
    else:
        if os.path.getsize(src) > 1048576:
            print("Call failed: file too large", file=sys.stderr); sys.exit(1)
        shutil.copyfile(src, icons + "/me"); st["IconFile"] = icons + "/me"
    json.dump(st, open(state, "w"))
else:
    sys.exit(2)
'''


def png(path: Path, w: int, h: int, blue: int = 120) -> Path:
    raw = b"".join(b"\x00" + bytes(c for x in range(w) for c in ((x * 7) % 256, (y * 5) % 256, blue))
                   for y in range(h))
    def chunk(t, d):
        return struct.pack(">I", len(d)) + t + d + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    path.write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0))
                     + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    return path


class AvatarTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.t = Path(self.tmp.name)
        (self.t / "icons").mkdir()
        (self.t / "tmp").mkdir()
        fake = self.t / "busctl"
        fake.write_text(FAKE_BUSCTL)
        fake.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.t), XDG_CONFIG_HOME=str(self.t / "cfg"),
                        XDG_CACHE_HOME=str(self.t / "cache"), TMPDIR=str(self.t / "tmp"), SUMI_SDDM_BUSCTL_TEST=str(fake),
                        FAKE_ACCOUNTS_STATE=str(self.t / "accounts.json"), FAKE_ACCOUNTS_ICONS=str(self.t / "icons"))

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, rc=0, env=None):
        p = subprocess.run([sys.executable, "-B", str(CLI), "avatar", *args, "--json"], env=env or self.env,
                           capture_output=True, text=True, timeout=120)
        self.assertEqual(p.returncode, rc, p.stdout + p.stderr)
        return json.loads(p.stdout)

    def assert_no_staging(self):
        self.assertEqual(list((self.t / "tmp").iterdir()), [])
        self.assertFalse((self.t / "cache" / "sumi-sddm" / "avatar").exists())

    def test_info_set_clear(self):
        d = self.cli("info")
        self.assertEqual((d["exists"], d["sddmUses"]), (False, ""))
        src = png(self.t / "photo.png", 1200, 800)
        d = self.cli("set", str(src))
        self.assertTrue(d["exists"])
        self.assertEqual(d["iconFile"], str(self.t / "icons" / "me"))
        self.assertEqual((d["source"]["width"], d["source"]["height"], d["size"]), (1200, 800, 512))
        icon = (self.t / "icons" / "me").read_bytes()
        self.assertEqual(icon[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", icon[16:24]), (512, 512), "recortado a un cuadrado de 512")
        self.assertLessEqual(len(icon), 1024 * 1024)
        self.assert_no_staging()
        d = self.cli("clear")
        self.assertFalse(Path(d["iconFile"]).exists())
        self.assertFalse(self.cli("info")["exists"])

    def test_rejections(self):
        self.assertEqual(self.cli("set", str(png(self.t / "tiny.png", 40, 40)), rc=1)["code"], "invalid")
        (self.t / "bad.jpg").write_bytes(b"not an image at all, really not" * 4)
        self.assertEqual(self.cli("set", str(self.t / "bad.jpg"), rc=1)["code"], "invalid")
        (self.t / "link.png").symlink_to(png(self.t / "ok.png", 200, 200))
        self.assertEqual(self.cli("set", str(self.t / "link.png"), rc=1)["code"], "invalid")
        self.assertFalse((self.t / "icons" / "me").exists())

    def test_accounts_service_down(self):
        env = dict(self.env, FAKE_ACCOUNTS_DOWN="1")
        self.assertEqual(self.cli("info", rc=1, env=env)["code"], "missing")

    def test_accounts_service_rejects_set_after_crop(self):
        src = png(self.t / "photo.png", 300, 300)
        env = dict(self.env, FAKE_ACCOUNTS_REJECT="1")
        self.assertEqual(self.cli("set", str(src), rc=1, env=env)["code"], "io")
        self.assertFalse((self.t / "icons" / "me").exists())
        self.assert_no_staging()

    def test_crop_and_write_errors_clean_staging(self):
        src = png(self.t / "photo.png", 300, 300)
        broken = self.t / "broken.png"
        broken.write_bytes(src.read_bytes()[:33])
        self.assertEqual(self.cli("set", str(broken), rc=1)["code"], "io")
        self.assert_no_staging()

        inject = """
import errno, runpy, sys
from unittest.mock import patch
sys.argv = sys.argv[1:]
with patch("shutil.copyfileobj", side_effect=OSError(errno.ENOSPC, "fixture: no space")):
    runpy.run_path(sys.argv[0], run_name="__main__")
"""
        p = subprocess.run([sys.executable, "-B", "-c", inject, str(CLI), "avatar", "set", str(src), "--json"],
                           env=self.env, capture_output=True, text=True, timeout=15)
        self.assertEqual(p.returncode, 1, p.stderr)
        self.assertEqual(json.loads(p.stdout)["code"], "io")
        self.assertFalse((self.t / "icons" / "me").exists())
        self.assert_no_staging()

    def launch_set(self, job, src):
        return subprocess.Popen([sys.executable, "-B", str(CLI), "avatar", "set", str(src), "--json"],
                                env=dict(self.env, FAKE_AVATAR_JOB=job), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)

    def test_concurrent_sets_send_their_own_image(self):
        images = {job: png(self.t / f"{job}.png", 420, 300, blue=blue) for job, blue in (("a", 20), ("b", 230))}
        expected = {}
        for job, src in images.items():
            self.cli("set", str(src))
            expected[job] = (self.t / "icons" / "me").read_bytes()
        self.assertNotEqual(expected["a"], expected["b"])

        with self.launch_set("a", images["a"]) as a, self.launch_set("b", images["b"]) as b:
            for process in (a, b):
                out, err = process.communicate(timeout=25)
                self.assertEqual(process.returncode, 0, out + err)
        for job in images:
            self.assertEqual((self.t / "icons" / job / "me").read_bytes(), expected[job])
        for job in images:
            self.assertEqual((self.t / f"accounts.json-{job}.mode").read_text(), "600 700")
        submitted = [(self.t / f"accounts.json-{job}.ready").read_text() for job in images]
        self.assertEqual(len(set(submitted)), 2, submitted)
        self.assert_no_staging()

    def test_termination_during_bus_call_cleans_staging(self):
        src = png(self.t / "photo.png", 300, 300)
        ready = self.t / "accounts.json-hold.ready"
        with self.launch_set("hold", src) as process:
            try:
                deadline = time.monotonic() + 10
                while not ready.exists() and process.poll() is None and time.monotonic() < deadline:
                    time.sleep(0.01)
                self.assertTrue(ready.is_file())
                self.assertTrue(Path(ready.read_text()).is_file())
            finally:
                if process.poll() is None:
                    process.terminate()
                out, err = process.communicate(timeout=10)
            self.assertEqual(process.returncode, 143, out + err)
        self.assert_no_staging()



class SddmUsesPolicy(unittest.TestCase):
    """Fase D: el tema sólo carga avatares de directorios de root; `sddmUses` dice eso, no lo que diga SDDM."""

    def status_for(self, icon_path: str, readable: bool = True) -> dict:
        from unittest import mock
        from sumiconf import avatar
        with tempfile.TemporaryDirectory() as home, \
                mock.patch.object(avatar, "user_object", return_value="/org/freedesktop/Accounts/User1000"), \
                mock.patch.object(avatar, "icon_file", return_value=icon_path), \
                mock.patch.object(avatar, "sddm_can_read", return_value=readable), \
                mock.patch("pathlib.Path.is_file", return_value=True):
            return avatar.status(Path(home))

    def test_accountsservice_icon_is_used(self):
        self.assertEqual(self.status_for("/var/lib/AccountsService/icons/kit")["sddmUses"],
                         "/var/lib/AccountsService/icons/kit")

    def test_anything_else_is_not(self):
        for path in ("/home/kit/.face", "/home/kit/.face.icon", "/tmp/x.png",
                     "/var/lib/AccountsService/icons-evil/kit"):
            with self.subTest(path=path):
                self.assertEqual(self.status_for(path)["sddmUses"], "")
        self.assertEqual(self.status_for("/var/lib/AccountsService/icons/kit", readable=False)["sddmUses"], "")


if __name__ == "__main__":
    unittest.main()
