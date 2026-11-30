"""Completions estáticas a partir del mismo argparse que ejecuta la CLI."""
from __future__ import annotations

import argparse
import shlex
from dataclasses import dataclass, field
from pathlib import Path

from .paths import ROOT
from .schema import Schema

TEMPLATES = ROOT / "tools" / "completions"
OUTPUT = ROOT / "packaging" / "completions"
FILES = {"fish": "sumi-sddm.fish", "bash": "sumi-sddm", "zsh": "_sumi-sddm"}
BANNER = "# Generado por tools/sumi-sddm gen desde argparse y el esquema. No editar a mano.\n"


@dataclass(frozen=True)
class Argument:
    names: tuple[str, ...]
    kind: str
    choices: tuple[str, ...]
    description: str
    metavar: str
    nargs: int | str | None
    repeatable: bool
    conflicts: tuple[str, ...]

    @property
    def takes_value(self) -> bool:
        return self.nargs != 0


@dataclass
class Command:
    path: str
    names: tuple[str, ...] = ()
    description: str = ""
    options: list[Argument] = field(default_factory=list)
    positional: Argument | None = None
    children: list[Command] = field(default_factory=list)

    def walk(self):
        yield self
        for child in self.children:
            yield from child.walk()


def inventory(parser: argparse.ArgumentParser, excluded=(), *, path="", names=(), description="") -> Command:
    """El acceso a las estructuras internas de argparse vive sólo en este adaptador."""
    root = Command(path, names, description)
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            help_by_name = {item.dest: item.help for item in action._choices_actions}
            by_parser = {}
            for name, child_parser in action.choices.items():
                by_parser.setdefault(child_parser, []).append(name)
            for child_parser, aliases in by_parser.items():
                name = aliases[0]
                help_text = help_by_name.get(name, "")
                if name in excluded or help_text == argparse.SUPPRESS:
                    continue
                child_path = f"{path}/{name}" if path else name
                root.children.append(inventory(child_parser, path=child_path, names=tuple(aliases), description=help_text))
            continue
        if action.help == argparse.SUPPRESS:
            continue

        choices = tuple(map(str, action.choices)) if action.choices is not None else ()
        kind = "choices" if choices else getattr(action, "completion_kind", "")
        arg_names = tuple(action.option_strings)
        conflicts = tuple(dict.fromkeys(
            option for group in parser._mutually_exclusive_groups if action in group._group_actions
            for other in group._group_actions if other is not action for option in other.option_strings
        ))
        repeats = isinstance(action, (argparse._AppendAction, argparse._AppendConstAction, argparse._CountAction))
        arg = Argument(arg_names, kind, choices, action.help or "", str(action.metavar or action.dest),
                       action.nargs, repeats or action.nargs in ("+", "*"), conflicts)
        if arg_names:
            if action.nargs not in (0, None, 1):
                raise ValueError(f"{parser.prog}: aridad de opción sin soporte: {arg_names}")
            root.options.append(arg)
        else:
            if root.positional or action.nargs not in (None, "?", "+", "*"):
                raise ValueError(f"{parser.prog}: aridad posicional sin soporte: {action.dest}")
            root.positional = arg
    if root.positional and root.children:
        raise ValueError(f"{parser.prog}: argumentos posicionales junto a subcomandos")
    return root


def assignments(schema: Schema) -> list[str]:
    return [f"{key}=" for key in schema.order]


def pairs(schema: Schema) -> list[str]:
    values = []
    for key in schema.order:
        entry = schema.keys[key]
        if entry["type"] == "enum":
            values.extend(f"{key}={value}" for value in entry["values"])
        elif entry["type"] == "bool":
            values.extend((f"{key}=true", f"{key}=false"))
    return values


def bash(root: Command, schema: Schema) -> dict[str, str]:
    contexts, transitions, values = [], [], []
    for command in root.walk():
        path = command.path
        commands = [name for child in command.children for name in child.names]
        options = [name for arg in command.options for name in arg.names]
        valued = [name for arg in command.options if arg.takes_value for name in arg.names]
        excluded = dict.fromkeys(
            " ".join(name for name in options if name in (*arg.names, *arg.conflicts))
            for arg in command.options if not arg.repeatable
        )
        settings = [f"{var}=({shlex.join(items)})" for var, items in (
            ("commands", commands), ("options", options), ("valued", valued), ("excluded", excluded),
        ) if items]
        if command.positional:
            settings.append(f"positional={shlex.quote(command.positional.kind)}")
            if command.positional.repeatable:
                settings.append("repeat_positional=1")
        contexts.append(f"        {shlex.quote(path)}) {'; '.join(settings)} ;;")
        for child in command.children:
            patterns = "|".join(shlex.quote(f"{path}/{name}") for name in child.names)
            transitions.append(f"                {patterns}) context={shlex.quote(child.path)} ;;")
        for arg in command.options:
            if not arg.takes_value or not arg.kind:
                continue
            patterns = "|".join(shlex.quote(f"{path}/{name}") for name in arg.names)
            result = f"candidates=({shlex.join(arg.choices)})" if arg.choices else f"kind={shlex.quote(arg.kind)}"
            values.append(f"            {patterns}) {result} ;;")
    return {"CONTEXTS": "\n".join(contexts), "TRANSITIONS": "\n".join(transitions),
            "OPTION_VALUES": "\n".join(values), "KEYS": shlex.join(schema.order),
            "PAIRS": shlex.join(pairs(schema)), "ASSIGNMENTS": shlex.join(assignments(schema))}


def fish_quote(value: str) -> str:
    return "'" + value.replace("\\", "\\\\").replace("'", "\\'") + "'"


def fish_words(values) -> str:
    return " ".join(map(fish_quote, values))


def fish_arguments(kind: str, choices, schema: Schema) -> list[str]:
    if kind == "file":
        return ["-a", "(__sumi_sddm_path)"]
    if kind == "directory":
        return ["-a", "(__fish_complete_directories)"]
    if kind == "pairs":
        return ["-a", "(__sumi_sddm_pairs)"]
    if kind in ("keys", "choices"):
        return ["-a", fish_words(schema.order if kind == "keys" else choices)]
    return []


def fish(root: Command, schema: Schema) -> dict[str, str]:
    transitions, options, entries, parents = [], [], [], []
    for command in root.walk():
        path = command.path
        if command.children:
            parents.append(path)
        for child in command.children:
            patterns = fish_words(f"{path}/{name}" for name in child.names)
            transitions += [f"                    case {patterns}",
                            f"                        set next {fish_quote(child.path)}"]
            condition = "__sumi_sddm_at " + fish_words((path, "command"))
            flags = ["-n", condition, "-a", fish_words(child.names), "-d", child.description]
            entries.append("complete -c sumi-sddm " + fish_words(flags))
        for arg in command.options:
            flags = []
            for name in arg.names:
                long = name.startswith("--")
                flags += ["-l" if long else "-s", name[2:] if long else name[1:]]
            if arg.takes_value:
                flags += ["-x"]
                flags += fish_arguments(arg.kind, arg.choices, schema)

            if arg.description:
                flags += ["-d", arg.description]
            mode = "option-repeat" if arg.repeatable else "option"
            condition = "__sumi_sddm_at " + fish_words((path, mode, *arg.names, *arg.conflicts))
            entries.append("complete -c sumi-sddm " + fish_words(["-n", condition, *flags]))
        for takes_value in (False, True):
            names = [f"{path}/{name}" for arg in command.options if arg.takes_value == takes_value for name in arg.names]
            if names:
                statement = "set valued yes" if takes_value else "true"
                options += [f"                case {fish_words(names)}", f"                    {statement}"]
        if command.positional:
            arg = command.positional
            flags = fish_arguments(arg.kind, arg.choices, schema)
            if flags:
                modes = (("first-path", flags), ("first-path-literal", ["-F"])) if arg.kind == "file" else (
                    ("repeat" if arg.repeatable else "first", flags),
                )
                for mode, flags in modes:
                    condition = "__sumi_sddm_at " + fish_words((path, mode))
                    entries.append("complete -c sumi-sddm " + fish_words(["-n", condition, *flags]))
    return {"TRANSITIONS": "\n".join(transitions), "OPTIONS": "\n".join(options), "PARENTS": fish_words(parents),
            "COMPLETIONS": "\n".join(entries), "PAIRS": fish_words(pairs(schema)),
            "ASSIGNMENTS": fish_words(assignments(schema))}


def zsh_action(arg: Argument, schema: Schema) -> str:
    if arg.kind in ("choices", "keys"):
        return f"({shlex.join(arg.choices if arg.choices else schema.order)})"
    return {"file": "_sumi_sddm_files", "directory": "_directories", "pairs": "_sumi_sddm_pairs"}.get(arg.kind, "")


def zsh_escape(text: str) -> str:
    for character in "\\:[]":
        text = text.replace(character, "\\" + character)
    return text


def zsh_name(command: Command) -> str:
    return "_sumi_sddm" + ("_" + command.path.replace("/", "_").replace("-", "_") if command.path else "")


def zsh(root: Command, schema: Schema) -> dict[str, str]:
    functions = []
    for command in root.walk():
        body = [f"{zsh_name(command)}() {{", "    local -a specs"]
        specs = []
        for arg in command.options:
            for name in arg.names:
                conflicts = [*arg.conflicts, *(alias for alias in arg.names if alias != name)]
                prefix = "(" + " ".join(conflicts) + ")" if conflicts else ""
                suffix = f"[{zsh_escape(arg.description)}]" if arg.description else ""
                spec = f"{prefix}{'*' if arg.repeatable else ''}{name}{'=' if arg.takes_value and name.startswith('--') else ''}{suffix}"
                if arg.takes_value:
                    spec += f":{zsh_escape(arg.metavar)}:{zsh_action(arg, schema)}"
                specs.append(spec)
        if command.positional:
            arg = command.positional
            place = "*:" if arg.repeatable else ("1::" if arg.nargs == "?" else "1:")
            specs.append(f"{place}{zsh_escape(arg.metavar)}:{zsh_action(arg, schema)}")
        if command.children:
            choices = [f"{name}:{child.description}" for child in command.children for name in child.names]
            body += ['    local curcontext="$curcontext" context state state_descr line', "    typeset -A opt_args",
                     f"    local -a commands=({shlex.join(choices)})"]
            specs += ["1:comando:->command", "*::argumentos:->subcommand"]
        context = "group" if command.children else "leaf"
        switches, valued = (" ".join(name for arg in command.options if arg.takes_value == takes_value for name in arg.names)
                            for takes_value in (False, True))
        call = "    _sumi_sddm_specs " + shlex.join((context, switches, valued)) + " "
        body += [call + "\\\n        " + " \\\n        ".join(map(shlex.quote, specs)) + " || return"]

        body.append('    _arguments ' + ('-C ' if command.children else '') + '-S "${specs[@]}"')
        if command.children:
            body[-1] += " && return 0"
            body += ["    case $state in", "        command) _describe 'comando' commands ;;",
                     "        subcommand)", "            case $line[1] in"]
            for child in command.children:
                patterns = "|".join(map(shlex.quote, child.names))
                body.append(f"                {patterns}) {zsh_name(child)} ;;")
            body += ["            esac ;;", "    esac"]
        body += ["}"]
        functions.append("\n".join(body))
    return {"FUNCTIONS": "\n\n".join(functions), "PAIRS": shlex.join(pairs(schema)),
            "ASSIGNMENTS": shlex.join(assignments(schema))}


def generate(parser: argparse.ArgumentParser, schema: Schema, excluded=()) -> dict[Path, str]:
    root = inventory(parser, excluded)
    result = {}
    for render in (fish, bash, zsh):
        shell = render.__name__
        template = (TEMPLATES / f"{shell}.in").read_text(encoding="utf-8")
        for name, content in render(root, schema).items():
            template = template.replace(f"@{name}@", content)
        header = "#compdef sumi-sddm\n" if shell == "zsh" else ""
        result[OUTPUT / FILES[shell]] = header + BANNER + "\n" + template
    return result
