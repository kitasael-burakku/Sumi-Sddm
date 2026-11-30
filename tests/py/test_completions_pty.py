"""Regresiones de Tab y de inserción de argumentos en terminales reales."""
from __future__ import annotations

import argparse
import contextlib
import errno
import io
import fcntl
import os
import pty
import re
import runpy
import select
import shutil
import signal
import struct
import subprocess
import tempfile
import termios
import time
import unittest
from pathlib import Path

from test_completions import BASH_COMPLETION, CLI
from sumiconf import completions
from sumiconf.schema import Schema, strict

PROMPT = b"SumiF2> "
SYNC = b"\x1e"
SHELL_SETUP = {
    "bash": r'''
if [[ $SUMI_COMPLETION_INSTALLED ]]; then
    source /etc/profile.d/bash_completion.sh
else
    source /usr/share/bash-completion/bash_completion
fi
PS1='SumiF2> '
record() { printf '%s' "$READLINE_LINE" > "$SUMI_BUFFER"; printf '\036'; }
clear_line() { READLINE_LINE=; READLINE_POINT=0; }
bind -x '"\C-xq":record'
bind -x '"\C-xk":clear_line'
bind '"\C-x?":possible-completions'
''',
    "fish": r'''
function fish_prompt; printf 'SumiF2> '; end
function record; commandline -b | string collect > "$SUMI_BUFFER"; printf '\036'; end
function list_candidates
    printf '\n'
    complete -C (commandline -p)
end
bind tab complete
bind \cx\? list_candidates
bind \cxq record
bind \cxk 'commandline -r ""'
''',
    "zsh": r'''
[[ -n $SUMI_SITE ]] && fpath=("$SUMI_SITE" $fpath)
autoload -Uz compinit
compinit -D ${SUMI_COMPINIT_MODE:+-u}
PS1='SumiF2> '
record() { printf '%s' "$BUFFER" > "$SUMI_BUFFER"; printf '\036'; }
clear_line() { BUFFER=; CURSOR=0; }
zle -N record
zle -N clear_line
bindkey -e
bindkey '^Xq' record
bindkey '^Xk' clear_line
bindkey '^X?' list-choices
bindkey '^Xg' complete-word
''',
}
DECOYS = ("sumi-sddm", "sumi-sddm-helper", "sudo", "pkexec", "systemctl", "busctl", "journalctl",
          "curl", "wget", "ssh", "nc", "ip", "ping", "sumi-f2-marker")


class Terminal:
    def __init__(self, directory, shell, scripts=None):
        self.shell = shell
        self.binary = shutil.which(shell)
        if not self.binary or (shell == "bash" and not BASH_COMPLETION.is_file()):
            raise unittest.SkipTest(f"{shell} o su infraestructura de completado no disponible")
        self.root = directory
        self.cwd = directory / "files"
        self.cwd.mkdir()
        self.buffer = directory / "buffer"
        self.marker = directory / "executions"
        self.home = directory / "home"
        self.home.mkdir()
        bin_dir = directory / "bin"
        bin_dir.mkdir()
        for name in DECOYS:
            self.executable(bin_dir / name, r'printf "%s\n" "$0" >> "$SUMI_MARKER"; exit 91')
        self.executable(bin_dir / "sumi_capture", r'printf "%s\0" "$@"')
        self.env = {
            "PATH": f"{bin_dir}:/usr/bin:/bin", "TERM": "dumb" if shell == "fish" else "xterm", "LC_ALL": "C.UTF-8",
            "HOME": str(self.home), "ZDOTDIR": str(self.home), "INPUTRC": "/dev/null",
            "XDG_CONFIG_HOME": str(self.home / ".config"), "XDG_DATA_HOME": str(self.home / ".local/share"),
            "XDG_CACHE_HOME": str(self.home / ".cache"), "XDG_STATE_HOME": str(self.home / ".local/state"),
            "SUMI_BUFFER": str(self.buffer), "SUMI_MARKER": str(self.marker), "fish_greeting": "",
            "SUMI_SITE": "", "SUMI_COMPLETION_INSTALLED": os.getenv("SUMI_COMPLETION_INSTALLED", ""),
        }
        if scripts is not None or not self.env["SUMI_COMPLETION_INSTALLED"]:
            data = directory / "share"
            suffix = {"bash": "bash-completion/completions", "fish": "fish/vendor_completions.d",
                      "zsh": "zsh/site-functions"}[shell]
            site = data / suffix
            site.mkdir(parents=True)
            name = completions.FILES[shell]
            payload = scripts[name] if scripts is not None else (completions.OUTPUT / name).read_text()
            (site / name).write_text(payload)
            self.env.update(BASH_COMPLETION_USER_DIR=str(data / "bash-completion"),
                            XDG_DATA_DIRS=f"{data}:/usr/local/share:/usr/share", SUMI_SITE=str(site))

        setup = directory / "setup"
        setup.write_text(SHELL_SETUP[shell])
        self.env["SUMI_SETUP"] = str(setup)
        (self.home / ".zshrc").write_text('source "$SUMI_SETUP"\n')
        # An extracted Zsh package can be put on PATH without installing it.
        prefix = Path(self.binary).resolve().parents[2]
        if shell == "zsh" and prefix != Path("/") and (prefix / "usr/share/zsh/functions").is_dir():
            # For /prefix/usr/bin/zsh, parents[2] is /prefix.
            zbase = prefix / "usr/share/zsh/functions/Completion"
            modules = next((prefix / "usr/lib/zsh").iterdir())
            fpath = " ".join(map(str, (zbase, *sorted(p for p in zbase.iterdir() if p.is_dir()))))
            (self.home / ".zshenv").write_text(f"SUMI_COMPINIT_MODE=1\nmodule_path=({modules})\nfpath=({fpath} $fpath)\n")
        flags = {"bash": ["--noprofile", "--rcfile", str(setup), "-i"],
                 "fish": ["-i", "-C", 'source "$SUMI_SETUP"'], "zsh": ["-di"]}[shell]
        start = time.perf_counter()
        self.pid, self.fd = pty.fork()
        if not self.pid:
            os.chdir(self.cwd)
            fcntl.ioctl(0, termios.TIOCSWINSZ, struct.pack("HHHH", 60, 144, 0, 0))
            os.execve(self.binary, [self.binary, *flags], self.env)
        try:
            self.read_until(PROMPT)
        except BaseException:
            self.close()
            raise
        self.start_ms = (time.perf_counter() - start) * 1000

    @staticmethod
    def executable(path, body):
        path.write_text("#!/bin/sh\n" + body + "\n")
        path.chmod(0o755)

    def close(self):
        os.close(self.fd)
        try:
            os.kill(self.pid, signal.SIGHUP)
        except ProcessLookupError:
            pass
        os.waitpid(self.pid, 0)

    def read_until(self, suffix):
        data = b""
        deadline = time.monotonic() + 5
        while suffix not in data:
            if not select.select([self.fd], [], [], max(0, deadline - time.monotonic()))[0]:
                raise AssertionError(f"{self.shell}: no apareció {suffix!r} en {data[-1300:]!r}")
            try:
                data += os.read(self.fd, 65536)
            except OSError as error:
                if error.errno != errno.EIO:
                    raise
                raise AssertionError(f"{self.shell} salió con {data[-1300:]!r}") from error
        return data

    def complete(self, line, *, cursor=None, listing=False, press=True, literal=False):
        edit = b"" if cursor is None else b"\x02" * (len(line) - cursor)
        os.write(self.fd, b"\x18k" + line.encode() + edit + b"\x18q")
        self.read_until(SYNC)
        start = time.perf_counter()
        trigger = b"\x18?" if listing else b"\t"
        if literal and self.shell == "zsh":
            trigger = b"\x18g"
        os.write(self.fd, (trigger if press else b"") + b"\x18q")
        screen = self.read_until(SYNC)
        elapsed = (time.perf_counter() - start) * 1000
        return self.buffer.read_text().removesuffix("\n"), screen.decode(errors="replace"), elapsed

    def argv(self, line):
        # El capturador recibe el búfer completo a través del parser normal del shell.
        command = "sumi_capture" + line.removeprefix("sumi-sddm")
        flags = {"bash": ["--noprofile", "--norc"], "fish": ["--no-config"], "zsh": ["-f"]}[self.shell]
        process = subprocess.run([self.binary, *flags, "-c", command], env=self.env, cwd=self.cwd,
                                 capture_output=True, check=True, timeout=5)
        return [os.fsdecode(arg) for arg in process.stdout.split(b"\0")[:-1]]


class InteractiveTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cli = runpy.run_path(str(CLI))
        cls.parser = cli["build_parser"]()
        cls.hidden = cli["DEV_COMMANDS"]

    def terminal(self, shell, scripts=None):
        tmp = tempfile.TemporaryDirectory(prefix="sumi-f2-")
        self.addCleanup(tmp.cleanup)
        terminal = Terminal(Path(tmp.name), shell, scripts)
        self.addCleanup(terminal.close)
        return terminal

    def argv_after_tab(self, terminal, line, expected, *, cursor=None, parser=None):
        buffer, screen, _ = terminal.complete(line, cursor=cursor)
        self.assertEqual(terminal.argv(buffer), expected, (line, buffer, screen))
        return (parser or self.parser).parse_args(expected)

    def paths(self, terminal):
        names = ("space two.png", "single 'quote'.png", 'double "quote".png', "café-雪.png", "日本語.png",
                 "-dash.png", "dollar $HOME.png", "paren (round).png", "back\\slash.png",
                 "long-" + "a" * 180 + ".png", 'equal=colon: "quoted".png',
                 "payload$(sumi-f2-marker).png", "tick`sumi-f2-marker`.png")
        for name in names:
            (terminal.cwd / name).touch()
        hidden = terminal.cwd / ".hidden"
        hidden.mkdir()
        (hidden / "photo.png").touch()
        for name in (*names, ".hidden/photo.png"):
            prefix = re.split(r"[^\w.-]", name, maxsplit=1)[0]
            if name.startswith("café"):
                prefix = "caf"
            if name == ".hidden/photo.png":
                prefix += "/p"
            with self.subTest(path=name):
                self.argv_after_tab(terminal, f"sumi-sddm avatar set -- {prefix}", ["avatar", "set", "--", name])
                opt_name, opt_prefix = ("./" + name, "./" + prefix) if name.startswith("-") else (name, prefix)
                self.argv_after_tab(terminal, f"sumi-sddm preview --out {opt_prefix}",
                                    ["preview", "--out", opt_name])
                self.argv_after_tab(terminal, f'sumi-sddm preview --out="{opt_prefix}',
                                    ["preview", f"--out={opt_name}"])
        self.assertFalse(terminal.marker.exists())

    def interactive(self, shell):
        terminal = self.terminal(shell)
        for line, expected in (
            ("sumi-sddm versi", ["version"]),
            ("sumi-sddm avatar inf", ["avatar", "info"]),
            ("sumi-sddm install --st", ["install", "--status"]),
            ("sumi-sddm uninstall --us", ["uninstall", "--user"]),
            ("sumi-sddm preview --backend so", ["preview", "--backend", "software"]),
            ("sumi-sddm preview --backend=so", ["preview", "--backend=software"]),
            ("sumi-sddm config get clockFor", ["config", "get", "clockFormat"]),
            ("sumi-sddm config set clockFormat=2", ["config", "set", "clockFormat=24h"]),
            ("sumi-sddm config set clockSeconds=t", ["config", "set", "clockSeconds=true"]),
            ("sumi-sddm config unset clockFormat clockSec", ["config", "unset", "clockFormat", "clockSeconds"]),
        ):
            with self.subTest(line=line):
                self.argv_after_tab(terminal, line, expected)
        self.context(terminal)
        self.paths(terminal)
        self.security(terminal)

    def context(self, terminal):
        (terminal.cwd / "fixture space.png").touch()
        listings = (
            ("", ("version", "config", "wallpaper", "avatar", "system", "install", "uninstall", "preview", "try")),
            ("config ", ("path", "schema", "show", "fonts", "get", "set", "unset", "edit", "validate", "reset", "restore")),
            ("install --user --", ("--help", "--json")),
            ("preview --scenario ", ("compact", "expanded", "secondary")),
            ("preview --backend=", ("auto", "opengl", "software")),
            ("config set clockFormat=", ("12h", "24h")),
            ("config set clockSeconds=", ("true", "false")),
        )
        for fragment, expected in listings:
            with self.subTest(listing=fragment):
                _, screen, _ = terminal.complete("sumi-sddm " + fragment, listing=True)
                for candidate in expected:
                    self.assertIn(candidate, screen)
                for hidden in (*self.hidden, "sumi-sddm-helper", "fixture space.png"):
                    self.assertNotRegex(screen, rf"(?<![\w-]){re.escape(hidden)}(?![\w-])")
                if fragment == "install --user --":
                    self.assertNotIn("--status", screen)
                if terminal.shell in ("fish", "zsh") and not fragment:
                    self.assertIn("consulta y edita los ajustes de usuario", screen)
                if terminal.shell in ("fish", "zsh") and fragment == "install --user --":
                    self.assertIn("respuesta JSON", screen)

        for marked, expected in (
            ("preview --j| --backend software", ["preview", "--json", "--backend", "software"]),
            ("preview --backend so|ftware --json", ["preview", "--backend", "software", "--json"]),
            ('preview --out "fix|" --json', ["preview", "--out", "fixture space.png", "--json"]),
            ('preview --out "fix|ture space.png" --json', ["preview", "--out", "fixture space.png", "--json"]),
            ("avatar se| fi", ["avatar", "set", "fi"]),
            ("-- ava| set fi", ["--", "avatar", "set", "fi"]),
            ("avatar -- se| fi", ["avatar", "--", "set", "fi"]),
            ("config validate fix|", ["config", "validate", "fixture space.png"]),
            ("wallpaper set fix| --json", ["wallpaper", "set", "fixture space.png", "--json"]),
            ("system log --boot -1 --j|", ["system", "log", "--boot", "-1", "--json"]),
            ("config set --json clockFormat=12h clockSeconds=f|",
             ["config", "set", "--json", "clockFormat=12h", "clockSeconds=false"]),
            ("config set clockFormat=12h -- clockSeconds=f|",
             ["config", "set", "clockFormat=12h", "--", "clockSeconds=false"]),
        ):
            with self.subTest(interactive=marked):
                line = "sumi-sddm " + marked
                self.argv_after_tab(terminal, line.replace("|", ""), expected, cursor=line.index("|"))
        if terminal.shell != "fish":
            self.argv_after_tab(terminal, "sumi-sddm preview --back=software", ["preview", "--backend=software"],
                                cursor=len("sumi-sddm preview --back"))

        for marked in (
            "avatar unknow|n fi", "avatar set --unrecognized fix|", "avatar set --json=1 fix|",
            "version fix|", "preview --size fix|", "config set fontFamily=fix|", "system deactivate fix|",
            "avatar set fixture.png fix|", "config get clockFormat clockSec|",
            "config set clockFormat=12h --json clockSeconds=f|",
            "preview --backend --json fix|", "install --user --st|", "preview --json --j|",
            "preview --out -d|",
        ) + (() if terminal.shell == "fish" else ("install --st| --user", "preview --j| --json")):
            with self.subTest(invalid=marked):
                line = "sumi-sddm " + marked
                original = line.replace("|", "")
                self.assertEqual(terminal.complete(original, cursor=line.index("|"))[0], original)

        with contextlib.redirect_stdout(io.StringIO()):
            for line in ("--he", "avatar --he", "avatar set --he"):
                buffer, _, _ = terminal.complete("sumi-sddm " + line)
                with self.assertRaises(SystemExit) as result:
                    self.parser.parse_args(terminal.argv(buffer))
                self.assertEqual(result.exception.code, 0)
        self.assertIsNone(self.parser.parse_args(["config", "validate"]).file)
        self.assertIsNone(self.parser.parse_args(["system", "deactivate"]).theme)

    def security(self, terminal):
        protected = {}
        for name in (".config/sumi-sddm/theme.conf.user", ".config/sumi-sddm/backgrounds/user.png",
                     ".cache/sumi-sddm/avatar.png", ".local/state/sumi-sddm/admin.json"):
            path = terminal.home / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(os.fsencode(name))
            protected[path] = path.read_bytes()
        for line in (
            "system ap", "wallpaper cl", "avatar cl", "config re", "install --us",
            'preview --out "$(sumi-f2-marker)"', "preview --out '`sumi-f2-marker`",
            "preview --out '${array[$(sumi-f2-marker)]}", "avatar set -- name; sumi-f2-marker ",
            "config set fontFamily='$(sumi-f2-marker)", 'config get "$HOME"',
            'preview --out "$(sumi-f2-marker)/fix"', 'preview --out "${array[$(sumi-f2-marker)]}/fix"',
            "preview --out ~$(sumi-f2-marker)/fix", "preview --out *(#qe:sumi-f2-marker:)",
        ):
            with self.subTest(security=line):
                # Zsh's default Tab may expand raw user input in ZLE before
                # dispatching any completion. Exercise the completion widget.
                terminal.complete("sumi-sddm " + line, literal=True)
                self.assertFalse(terminal.marker.exists())
        self.assertEqual({path: path.read_bytes() for path in protected}, protected)


    def test_bash(self):
        self.interactive("bash")

    def test_fish(self):
        self.interactive("fish")

    def test_zsh(self):
        self.interactive("zsh")

    def test_repeated_options_from_parser(self):
        parser = argparse.ArgumentParser(prog="sumi-sddm")
        parser.add_argument("--tag", choices=("alpha", "beta"), action="append", help="repetible")
        schema = Schema.load()
        scripts = {path.name: data for path, data in completions.generate(parser, schema).items()}
        for shell in SHELL_SETUP:
            if not shutil.which(shell) or (shell == "bash" and not BASH_COMPLETION.is_file()):
                continue
            with self.subTest(shell=shell):
                terminal = self.terminal(shell, scripts)
                buffer, screen, _ = terminal.complete("sumi-sddm --tag alpha --ta")
                option = "--tag=" if shell == "zsh" else "--tag"
                self.assertEqual(terminal.argv(buffer), ["--tag", "alpha", option], screen)
                parsed = self.argv_after_tab(terminal, "sumi-sddm --tag alpha --tag=b",
                                             ["--tag", "alpha", "--tag=beta"], parser=parser)
                self.assertEqual(parsed.tag, ["alpha", "beta"])

    def test_schema_pairs_pass_strict_cli_validation(self):
        schema = Schema.load()
        for pair in completions.pairs(schema):
            key, value = pair.split("=", 1)
            args = self.parser.parse_args(["config", "set", pair])
            self.assertEqual(args.pairs, [pair])
            strict(schema.entry(key), value)


if __name__ == "__main__":
    unittest.main()
