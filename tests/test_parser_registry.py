"""Every command is registered once.

The parser is built from a registry that lists one ``register`` call per command. A second call
for the same command is invisible until the parser is built, and then it is fatal: argparse
refuses the duplicate subparser, so the program will not start at all on the interpreter that
reaches it first. This test builds the parser and counts what came out, which is the only way to
see the mistake before a user does.
"""

from __future__ import annotations

import argparse

from rotessa.cli.parser import build_parser


def _subparsers(
    parser: argparse.ArgumentParser,
) -> argparse._SubParsersAction[argparse.ArgumentParser]:
    """The subparsers action under one parser, which is where the registered names live."""
    return next(
        action for action in parser._actions if isinstance(action, argparse._SubParsersAction)
    )


def command_names(parser: argparse.ArgumentParser) -> list[str]:
    """Every subcommand name under one parser, one level down."""
    names: list[str] = []
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            names.extend(action.choices)
    return names


def test_the_parser_builds_without_a_duplicate_subcommand():
    parser = build_parser()
    assert command_names(parser)


def test_no_command_is_registered_twice_under_report():
    parser = build_parser()
    reports = _subparsers(parser).choices["report"]
    names = command_names(reports)
    duplicates = {name for name in names if names.count(name) > 1}
    assert duplicates == set()


def test_every_report_command_has_a_handler():
    parser = build_parser()
    reports = _subparsers(parser).choices["report"]
    for name, sub in _subparsers(reports).choices.items():
        assert sub.get_default("handler") is not None, name
