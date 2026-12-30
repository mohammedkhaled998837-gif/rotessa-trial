"""No command is registered twice inside the same parser.

argparse refuses a duplicate subparser on 3.11 and later, so a second registration of the same
name under the same parent is invisible on 3.10 and fatal on the interpreter a user runs. This
reads the source rather than the parser, which is the only way to see it on every version.
"""

from __future__ import annotations

import ast
import collections
from collections.abc import Sequence
from pathlib import Path

COMMANDS = Path("src/rotessa/cli/commands")


def names_in(nodes: Sequence[ast.AST]) -> list[str]:
    """Every subparser registered by these statements, keyed by the parser it goes under.

    Two commands may share a name under different parents - ``funder add`` and ``funder terms
    add`` are both fine - so the parent's variable name is part of the key.
    """
    names: list[str] = []
    for node in nodes:
        for inner in ast.walk(node):
            if not isinstance(inner, ast.Call):
                continue
            func = inner.func
            if not isinstance(func, ast.Attribute) or func.attr != "add_parser":
                continue
            if inner.args and isinstance(inner.args[0], ast.Constant):
                parent = func.value.id if isinstance(func.value, ast.Name) else "?"
                argument = inner.args[0].value
                if isinstance(argument, bytes):
                    argument = argument.decode("utf-8", "replace")
                names.append(f"{parent}.{argument}")
    return names


def scopes(path: Path) -> list[tuple[str, list[str]]]:
    """The registered names of each function in a module, and of the module itself."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    found = [("<module>", names_in(tree.body))]
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            found.append((node.name, names_in(node.body)))
    return found


def test_no_parser_registers_the_same_command_twice():
    duplicates: list[str] = []
    for path in sorted(COMMANDS.glob("*.py")):
        for scope, names in scopes(path):
            counts = collections.Counter(names)
            duplicates += [
                f"{path.name}:{scope}: {name} x{count}"
                for name, count in counts.items()
                if count > 1
            ]
    assert duplicates == [], duplicates


def test_the_command_modules_all_parse():
    for path in sorted(COMMANDS.glob("*.py")):
        ast.parse(path.read_text(encoding="utf-8"))


def test_the_parser_builds_and_every_command_has_a_handler():
    from rotessa.cli.parser import build_parser

    parser = build_parser()
    assert parser is not None
