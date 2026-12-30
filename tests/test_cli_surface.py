"""What the tool says it does and what the parser actually accepts, compared.

The failure this file exists for is a command that is documented and released but
never wired into the parser: every test passes because they all call the service,
and the user gets "invalid choice". So the comparison is made against the parser
itself, and against every command the changelog claims to have added.
"""

from __future__ import annotations

import argparse
import re
from functools import lru_cache
from pathlib import Path

from rotessa.cli.parser import build_parser

ROOT = Path(__file__).resolve().parent.parent
OPERATIONS = ROOT / "docs" / "operations.md"
CHANGELOG = ROOT / "CHANGELOG.md"

#: `rotessa group action` as written in the docs.
COMMAND = re.compile(r"\brotessa ([a-z][a-z-]*) ([a-z][a-z-]*)\b")
#: A release note names the command in backticks without the program name.
SPAN = re.compile(r"`([a-z][a-z-]*) ([a-z][a-z-]*)")


@lru_cache(maxsize=1)
def command_paths() -> frozenset[str]:
    """Every command the parser accepts, as ``group action``.

    Built once: the guide names a few hundred commands, and rebuilding the parser for
    each of them turned a comparison into half a minute of work.
    """
    parser = build_parser()
    paths: set[str] = set()
    for action in parser._actions:
        if not isinstance(action, argparse._SubParsersAction):
            continue
        for group, group_parser in action.choices.items():
            children = [
                child
                for child in group_parser._actions
                if isinstance(child, argparse._SubParsersAction)
            ]
            if not children:
                paths.add(group)
                continue
            for child in children:
                for name in child.choices:
                    paths.add(f"{group} {name}")
    return frozenset(paths)


def changelog_commands() -> set[str]:
    """The commands the changelog names, ignoring the tools it also mentions.

    A release note talks about `git tag` and `ruff check` as well as about the
    tool's own commands, so only a pair whose first word is one of this tool's
    groups counts as a claim about the parser.
    """
    groups = {path.split()[0] for path in command_paths()}
    text = CHANGELOG.read_text(encoding="utf-8")
    return {f"{group} {action}" for group, action in SPAN.findall(text) if group in groups}


#: A top-level command has no action, so it is named by the program and one word.
TOP_LEVEL = re.compile(r"\brotessa ([a-z][a-z-]*)\b")


def mentioned(text: str) -> set[str]:
    """The commands a document names, with or without an action."""
    pairs = {f"{group} {action}" for group, action in COMMAND.findall(text)}
    # A group name on its own ("rotessa client") is prose, not a command; only a
    # word the parser accepts without an action is one.
    paths = command_paths()
    singles = {word for word in TOP_LEVEL.findall(text) if word in paths}
    return pairs | singles


def test_every_documented_command_is_wired_into_the_parser() -> None:
    documented = mentioned(OPERATIONS.read_text(encoding="utf-8"))

    assert documented, "the operations guide names no commands at all"
    assert documented <= command_paths(), "documented but not accepted by the parser: " + ", ".join(
        sorted(documented - command_paths())
    )


def test_every_command_the_changelog_added_exists() -> None:
    """A release note that names a command is a promise the parser has to keep."""
    added = changelog_commands()

    assert added, "the changelog names no commands"
    assert added <= command_paths(), "released but not accepted by the parser: " + ", ".join(
        sorted(added - command_paths())
    )


def test_every_command_is_documented_somewhere() -> None:
    """The other direction: a command nobody wrote down is a command nobody finds."""
    operations = mentioned(OPERATIONS.read_text(encoding="utf-8"))
    changelog = {
        f"{group} {action}" for group, action in SPAN.findall(CHANGELOG.read_text(encoding="utf-8"))
    }

    assert command_paths() <= operations | changelog, (
        "accepted by the parser but named nowhere: "
        + ", ".join(sorted(command_paths() - (operations | changelog)))
    )


def test_the_readme_quick_start_uses_real_commands() -> None:
    readme = (ROOT / "README.md").read_text(encoding="utf-8")

    assert mentioned(readme) <= command_paths(), (
        "the quick start uses commands the parser does not accept: "
        + ", ".join(sorted(mentioned(readme) - command_paths()))
    )
