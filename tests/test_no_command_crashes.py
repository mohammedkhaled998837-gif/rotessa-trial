"""Every command, run once, with nothing to stop a crash escaping.

A bug that makes one command raise is invisible to tests that call the domain
functions directly and to a suite that never walks the parser: `report ageing`
crashed with a plain `TypeError` for weeks because no test ever ran it. This
builds the smallest legal argument list for every leaf command from the parser
itself and runs it against a seeded database, insisting that whatever happens is
an answer (a status and a message) rather than an exception.
"""

from __future__ import annotations

import argparse
from collections.abc import Iterator
from pathlib import Path

import pytest

from rotessa.cli.main import main
from rotessa.cli.parser import build_parser

PLACEHOLDER = {
    "date": "2026-03-02",
    "int": "1",
}


def leaf_commands() -> list[list[str]]:
    """Every path through the parser that ends at a command with a handler."""
    parser = build_parser()
    found: list[list[str]] = []

    def walk(current: argparse.ArgumentParser, path: list[str]) -> None:
        actions = [
            action for action in current._actions if isinstance(action, argparse._SubParsersAction)
        ]
        if not actions:
            if path:
                found.append(path)
            return
        for action in actions:
            for name, sub in action.choices.items():
                walk(sub, [*path, name])

    walk(parser, [])
    return found


def arguments_for(command: list[str]) -> list[str]:
    """The smallest legal argument list for one command, taken from its parser."""
    parser = build_parser()
    current: argparse.ArgumentParser = parser
    for name in command:
        actions = [
            action for action in current._actions if isinstance(action, argparse._SubParsersAction)
        ]
        current = actions[0].choices[name]
    argv: list[str] = list(command)
    for action in current._actions:
        if isinstance(action, argparse._HelpAction) or not action.required:
            continue
        if action.dest in {"command"}:
            continue
        if action.option_strings:
            flag = action.option_strings[0]
            value = PLACEHOLDER.get(type(action.type).__name__, "X")
            if isinstance(action, argparse._SubParsersAction):
                continue
            argv.extend([flag, value])
        else:
            argv.append(PLACEHOLDER.get(type(action.type).__name__, "X"))
    return argv


SEED: tuple[tuple[str, ...], ...] = (
    (
        "funder",
        "add",
        "--name",
        "City Council",
        "--rate",
        "24.00",
        "--funded-minutes",
        "120",
    ),
    ("client", "add", "--name", "Ada Mensah", "--funder", "FUN-001"),
    ("plan", "add", "CLI-0001", "--starts", "2026-03-02"),
    (
        "plan",
        "line",
        "CLI-0001",
        "--weekday",
        "mon",
        "--from",
        "09:00",
        "--to",
        "11:00",
        "--minutes",
        "60",
        "--task",
        "personal care",
        "--skill",
        "moving",
    ),
    (
        "carer",
        "add",
        "--name",
        "Nadia Haddad",
        "--contract",
        "600",
        "--pay",
        "15.00",
        "--skill",
        "moving",
    ),
    (
        "training",
        "add",
        "CAR-0001",
        "--course",
        "moving_and_handling",
        "--completed",
        "2026-02-02",
    ),
)


@pytest.fixture(scope="module")
def seeded_desk(tmp_path_factory: pytest.TempPathFactory) -> Path:
    """One seeded database, built once, so the sweep stays cheap to run."""
    directory = tmp_path_factory.mktemp("sweep")
    path = directory / "template.db"
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("ROTESSA_DB", str(path))
        patch.setenv("ROTESSA_ACTOR", "coordinator")
        assert main(["db", "init"]) == 0
        for command in SEED:
            assert main([*command, "--json"]) == 0, " ".join(command)
    return path


@pytest.fixture
def desk(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, seeded_desk: Path) -> Iterator[None]:
    """A copy of the seeded desk, because a command may write.

    Seeded rather than empty, because an empty database stops most commands at
    "nothing here yet" and never reaches the code that crashed.
    """
    copy = tmp_path / "desk.db"
    copy.write_bytes(seeded_desk.read_bytes())
    monkeypatch.setenv("ROTESSA_DB", str(copy))
    monkeypatch.setenv("ROTESSA_ACTOR", "coordinator")
    yield


@pytest.mark.parametrize("command", leaf_commands(), ids=lambda command: " ".join(command))
def test_the_command_answers_instead_of_raising(command: list[str], desk: None) -> None:
    argv = arguments_for(command)

    try:
        status = main([*argv, "--json"])
    except SystemExit as ended:  # argparse refusing the placeholder is still an answer
        assert ended.code in (0, 2)
        return

    assert status in (0, 1, 2), f"{' '.join(argv)} returned {status}"
