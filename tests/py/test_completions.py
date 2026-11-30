"""El parser real alimenta las tres completions de distribución."""
from __future__ import annotations

import argparse
import os
import re
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.dont_write_bytecode = True
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

from sumiconf import completions
from sumiconf.schema import Schema

CLI = ROOT / "tools/sumi-sddm"
BASH_COMPLETION = Path("/usr/share/bash-completion/bash_completion")
SHELLS = {"bash": ("--noprofile", "--norc", "-n"), "fish": ("--no-config", "-n"), "zsh": ("-f", "-n")}


class GenerationTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cli = runpy.run_path(str(CLI))
        cls.parser = cli["build_parser"]()
        cls.hidden = cli["DEV_COMMANDS"]
        cls.schema = Schema.load()

    def test_inventory_follows_argparse_at_each_level(self):
        model = completions.inventory(self.parser, self.hidden)
        model_by_path = {command.path: command for command in model.walk()}

        def check_parser(parser, path=""):
            command = model_by_path.pop(path)
            self.assertEqual({name for arg in command.options for name in arg.names}, set(parser._option_string_actions))
            for action in parser._actions:
                if isinstance(action, argparse._SubParsersAction):
                    expected = {name: child for name, child in action.choices.items() if path or name not in self.hidden}
                    self.assertEqual({name for child in command.children for name in child.names}, set(expected))
                    for name, parser in expected.items():
                        check_parser(parser, f"{path}/{name}" if path else name)
                elif not action.option_strings:
                    self.assertEqual(command.positional.nargs, action.nargs)
                    self.assertEqual(command.positional.metavar, action.metavar or action.dest)
                elif action.choices:
                    option = next(arg for arg in command.options if arg.names == tuple(action.option_strings))
                    self.assertEqual(option.choices, tuple(action.choices))
        check_parser(self.parser)
        self.assertFalse(model_by_path)

    def test_renderers_use_new_parser_definitions_without_changes_to_templates(self):
        cli = runpy.run_path(str(CLI))
        parser = cli["build_parser"]()
        commands = next(action for action in parser._actions if isinstance(action, argparse._SubParsersAction))
        extra = commands.add_parser("fixture-command", aliases=["fixture-alias"], help="prueba de las definiciones")
        extra.add_argument("--fixture-mode", choices=["alpha-value", "beta-value"], action="append")
        commands.add_parser("fixture-hidden", help=argparse.SUPPRESS)
        for target, data in completions.generate(parser, self.schema, self.hidden).items():
            with self.subTest(target=target.name):
                for token in ("fixture-command", "fixture-alias", "fixture-mode", "alpha-value", "beta-value"):
                    self.assertIn(token, data)
                self.assertNotIn("fixture-hidden", data)

    def test_generation_matches_tracked_files(self):
        for path, data in completions.generate(self.parser, self.schema, self.hidden).items():
            self.assertEqual(path.read_bytes(), data.encode("utf-8"), path.name)

    def test_cli_regenerates_deterministically_and_reports_stale_outputs(self):
        with tempfile.TemporaryDirectory(prefix="sumi-gen-") as temp:
            repo = Path(temp)
            for directory in ("tools", "schema"):
                shutil.copytree(ROOT / directory, repo / directory)
            (repo / "tests").mkdir()

            def gen(*args, seed):
                return subprocess.run(
                    [sys.executable, "-B", str(repo / "tools/sumi-sddm"), "gen", *args],
                    env=dict(os.environ, PYTHONHASHSEED=str(seed)), capture_output=True, text=True, timeout=15,
                )

            result = gen(seed=11)
            self.assertEqual(result.returncode, 0, result.stderr)
            generated = repo / "packaging/completions"
            before = {path.name: path.read_bytes() for path in generated.iterdir()}
            self.assertEqual(set(before), set(completions.FILES.values()))
            altered, missing = generated / completions.FILES["bash"], generated / completions.FILES["zsh"]
            altered.write_text("# fixture: stale\n")
            missing.unlink()
            result = gen("--check", seed=37)
            self.assertEqual(result.returncode, 1, result.stderr + result.stdout)
            self.assertIn("desactualizado: packaging/completions/" + altered.name, result.stdout)
            self.assertIn("desactualizado: packaging/completions/" + missing.name, result.stdout)
            self.assertEqual(altered.read_text(), "# fixture: stale\n")
            self.assertFalse(missing.exists())
            result = gen(seed=37)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(before, {path.name: path.read_bytes() for path in generated.iterdir()})
            self.assertEqual(gen("--check", seed=73).returncode, 0)

    def test_scripts_have_no_privileged_or_dynamic_command_calls(self):
        forbidden = "sudo|pkexec|busctl|systemctl|journalctl|curl|wget|python[0-9]*|sumi-sddm|eval"
        calls = re.compile(rf"(?:^|[;&|()]\s*)[ \t]*(?:(?:command|exec)\s+)?(?:/[\w/-]+/)?"
                           rf"(?:{forbidden})(?=\s|$)", re.MULTILINE)
        for name in completions.FILES.values():
            path = completions.OUTPUT / name
            lines = (line for line in path.read_text().splitlines() if not line.lstrip().startswith("#"))
            self.assertIsNone(calls.search("\n".join(lines)), name)


class ShellSyntaxTest(unittest.TestCase):
    def check_syntax(self, shell):
        executable = shutil.which(shell)
        if not executable:
            self.skipTest(f"{shell} no está disponible")
        result = subprocess.run([executable, *SHELLS[shell], str(completions.OUTPUT / completions.FILES[shell])],
                                capture_output=True, text=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_bash(self):
        self.check_syntax("bash")

    def test_fish(self):
        self.check_syntax("fish")

    def test_zsh(self):
        self.check_syntax("zsh")


class CandidatesTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="sumi-complete-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "-photo 'one'.png").touch()
        (self.root / "col words:xyz.png").touch()
        (self.root / "fixture-cache").mkdir()
        (self.root / "bin").mkdir()
        self.marker = self.root / "unexpected-command"
        for name in ("sumi-sddm", "sudo", "pkexec", "busctl", "systemctl", "journalctl", "curl", "wget", "python3"):
            stub = self.root / "bin" / name
            stub.write_text('#!/bin/sh\nprintf "%s\\n" "$0" >> "$SUMI_TEST_MARKER"\nexit 91\n')
            stub.chmod(0o755)
        self.env = dict(os.environ, HOME=str(self.root), XDG_CONFIG_HOME=str(self.root / "config"),
                        XDG_DATA_HOME=str(self.root / "data"), XDG_CACHE_HOME=str(self.root / "cache"),
                        SUMI_TEST_MARKER=str(self.marker), SUMI_TEST_PATH=str(self.root / "bin"))

    def bash(self, *words, line=None):
        if not BASH_COMPLETION.is_file():
            self.skipTest("bash-completion no está disponible")
        harness = r'''
source "$1"
source "$2"
COMP_LINE=$3
shift 3
export PATH=$SUMI_TEST_PATH
COMP_WORDS=("$@")
COMP_POINT=${#COMP_LINE}
COMP_CWORD=$(($# - 1))
_sumi_sddm_complete sumi-sddm "${COMP_WORDS[COMP_CWORD]}" "${COMP_WORDS[COMP_CWORD-1]}"
printf '%s\n' "${COMPREPLY[@]}"
'''
        process = subprocess.run(
            ["bash", "--noprofile", "--norc", "-c", harness, "bash", str(BASH_COMPLETION),
             str(completions.OUTPUT / "sumi-sddm"), "sumi-sddm " + (line if line is not None else " ".join(words)),
             "sumi-sddm", *words],
            cwd=self.root, env=self.env, capture_output=True, text=True, timeout=10, check=True,
        )
        return set(filter(None, process.stdout.splitlines()))

    def fish(self, line):
        fish = shutil.which("fish")
        if not fish:
            self.skipTest("fish no está disponible")
        process = subprocess.run(
            [fish, "--no-config", "-c", 'source $argv[1]; set -gx PATH $SUMI_TEST_PATH; complete -C "$argv[2]"',
             str(completions.OUTPUT / "sumi-sddm.fish"), "sumi-sddm " + line],
            cwd=self.root, env=self.env, capture_output=True, text=True, timeout=10, check=True,
        )
        return {item.split("\t")[0] for item in process.stdout.splitlines()}

    def test_bash_candidates_and_read_only_execution(self):
        self.assertEqual(self.bash("avatar", ""), {"info", "set", "clear"})
        self.assertEqual(self.bash("preview", "--backend", ""), {"auto", "opengl", "software"})
        self.assertEqual(self.bash("preview", "--backend", "=", "so", line="preview --backend=so"), {"software"})
        self.assertEqual(self.bash("install", "--user", "--"), {"--help", "--json"})
        self.assertEqual(self.bash("config", "set", "clockFormat", "=", line="config set clockFormat="),
                         {"12h", "24h"})
        self.assertEqual(self.bash("avatar", "set", "--", "-ph"), {"-photo 'one'.png"})
        self.assertEqual(self.bash("preview", "--out", "col"), {"col words:xyz.png"})
        self.assertEqual(self.bash("gen", ""), set())
        self.assertEqual(self.bash("preview", "--out", '$(pkexec fake)'), set())
        self.assertFalse(self.marker.exists())

    def test_fish_candidates_and_read_only_execution(self):
        self.assertEqual(self.fish("avatar "), {"info", "set", "clear"})
        self.assertEqual(self.fish("preview --backend "), {"auto", "opengl", "software"})
        self.assertEqual(self.fish("preview --backend=so"), {"--backend=software"})
        self.assertEqual(self.fish("install --user --"), {"--help", "--json"})
        self.assertEqual(self.fish("config set clockFormat="), {"clockFormat=12h", "clockFormat=24h"})
        self.assertEqual(self.fish("avatar set -- -ph"), {"-photo 'one'.png"})
        self.assertEqual(self.fish('preview --out="col words:x'), {"--out=col words:xyz.png"})
        self.assertEqual(self.fish("gen "), set())
        self.assertEqual(self.fish("preview --out=$(pkexec fake)"), set())
        self.assertFalse(self.marker.exists())


if __name__ == "__main__":
    unittest.main()
