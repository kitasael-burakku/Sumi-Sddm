from __future__ import annotations

import argparse
import contextlib
import errno
import io
import json
import os
import runpy
import stat
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from test_helper import png

ROOT = Path(__file__).resolve().parents[2]


class WallpaperDurability(unittest.TestCase):
    def setUp(self):
        private = tempfile.TemporaryDirectory(prefix="sumi-wallpaper-")
        self.addCleanup(private.cleanup)
        self.home = Path(private.name)
        env = patch.dict(os.environ, {"HOME": str(self.home), "XDG_CONFIG_HOME": str(self.home / "config")})
        env.start()
        self.addCleanup(env.stop)
        self.cli = runpy.run_path(str(ROOT / "tools/sumi-sddm"))
        self.cmd = self.cli["cmd_wallpaper"]
        self.cfg = self.cli["paths"].config_dir()
        self.conf = self.cfg / "theme.conf.user"
        self.staged = self.cfg / "backgrounds"
        self.src1 = self.home / "first.png"
        self.src2 = self.home / "second.png"
        png(self.src1, color=(20, 40, 60))
        png(self.src2, color=(40, 60, 80))

    def command(self, op, file=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(self.cmd(argparse.Namespace(op=op, json=True, file=file, expect=None)), 0)
        return json.loads(out.getvalue())

    def test_save_enospc_preserves_selected_file_even_with_same_extension(self):
        old = self.cfg / self.command("set", self.src1)["background"]
        old_conf = self.conf.read_bytes()
        with patch.dict(self.cmd.__globals__, save_user=failed_write):
            with self.assertRaises(OSError) as error:
                self.command("set", self.src2)
        self.assertEqual(error.exception.errno, errno.ENOSPC)
        self.assertEqual(self.conf.read_bytes(), old_conf)
        self.assertEqual(old.read_bytes(), self.src1.read_bytes())
        self.assertFalse(list(self.staged.glob(".*.tmp")))

    def test_rename_is_synced_before_publishing_the_configuration(self):
        image = self.cli["image"]
        save = self.cli["save_user"]
        order = []

        def sync(path):
            self.assertTrue((path / "user.png").is_file())
            self.assertFalse(self.conf.exists())
            order.append("background")
            image_sync(path)

        def publish(*args):
            order.append("settings")
            save(*args)

        image_sync = image.fsync_directory
        with patch.object(image, "fsync_directory", side_effect=sync), patch.dict(self.cmd.__globals__, save_user=publish):
            self.command("set", self.src1)
        staged = self.staged / "user.png"
        self.assertEqual(order, ["background", "settings"])
        self.assertEqual((stat.S_IMODE(staged.stat().st_mode), staged.stat().st_uid), (0o644, os.getuid()))

    def test_failed_partial_copy_and_interrupted_temporaries(self):
        old = self.cfg / self.command("set", self.src1)["background"]
        stale = self.staged / ".user.12345.tmp"
        stale.write_text("abandoned")

        def partial(_src, dst, _size):
            dst.write(b"partial")
            failed_write()

        with patch.object(self.cli["image"].shutil, "copyfileobj", side_effect=partial):
            with self.assertRaises(OSError):
                self.command("set", self.src2)
        self.assertEqual(old.read_bytes(), self.src1.read_bytes())
        self.assertFalse(list(self.staged.glob(".*.tmp")))

    def test_reset_backup_keeps_its_wallpaper_after_set_and_clear(self):
        first = self.cfg / self.command("set", self.src1)["background"]
        unrelated = self.staged / "user.notes"
        unrelated.write_text("unmanaged")
        schema = self.cli["Schema"].load()
        self.cli["config_write"](schema, argparse.Namespace(op="reset"))
        second = self.cfg / self.command("set", self.src2)["background"]
        self.assertNotEqual(first, second)
        self.command("clear")
        self.assertTrue(first.exists())
        self.assertFalse(second.exists())
        self.assertEqual(unrelated.read_text(), "unmanaged")
        self.cli["config_write"](schema, argparse.Namespace(op="restore"))
        self.assertEqual(self.command("info")["file"], str(first))
        self.assertEqual(first.read_bytes(), self.src1.read_bytes())

    def test_versioned_user_filename_keeps_legacy_apply_format(self):
        self.command("set", self.src1)
        doc = self.command("set", self.src2)
        self.assertNotEqual(doc["background"], "backgrounds/user.png")
        payload, expected, stamp = self.cli["system_package"](self.cli["Schema"].load())
        header, _, data = payload.partition(b"\n")
        count = json.loads(header)["conf"]
        self.assertEqual(self.cli["ini"].parse(data[:count].decode())["background"], "backgrounds/user.png")
        self.assertEqual(data[count:], self.src2.read_bytes())
        self.assertIn("backgrounds/user.png", expected)
        self.assertEqual(stamp, doc["stamp"])


def failed_write(*_args):
    raise OSError(errno.ENOSPC, "No space left on device")
