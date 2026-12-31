"""The entry point: parse, dispatch, and translate failures into exit codes."""

from __future__ import annotations

import argparse
import json
import sys
from collections.abc import Sequence
from pathlib import Path

from rotessa.cli.context import (
    CliContext,
    actor_from,
    build_clock,
    default_database_path,
    open_database,
)
from rotessa.cli.parser import build_parser
from rotessa.errors import ExitStatus, RotessaError
from rotessa.observability import configure_logging, log_event

#: The parser, built on first use and kept for the life of the process.
_PARSER: argparse.ArgumentParser | None = None


def parser() -> argparse.ArgumentParser:
    """The command parser, built once per process.

    Walking every command and its options costs more than parsing a command line does,
    and a process that runs several commands - a test, a script, an editor integration -
    pays it once. Parsing leaves nothing behind that a later call could see, so the same
    parser answers every call.
    """
    global _PARSER
    if _PARSER is None:
        _PARSER = build_parser()
    return _PARSER


def main(argv: Sequence[str] | None = None) -> int:
    """Run one command and return its exit status."""
    args = parser().parse_args(argv)
    configure_logging(getattr(args, "log_level", "quiet"))
    try:
        database_path = args.db if args.db else default_database_path()
        database = open_database(Path(database_path).expanduser(), create_directory=True)
    except RotessaError as error:
        return _report(error, args)
    with database:
        context = CliContext(
            database=database,
            clock=build_clock(),
            actor=actor_from(args.actor),
            json_mode=args.json,
            stdout=sys.stdout,
            report_heading=""
            if getattr(args, "csv", False)
            else getattr(args, "report_heading", ""),
        )
        try:
            handler = args.handler
            status = int(handler(context, args))
        except RotessaError as error:
            return _report(error, args)
        except BrokenPipeError:
            return int(ExitStatus.OK)
    return status


def _report(error: RotessaError, args: object) -> int:
    """Write the failure in the requested form and return its exit status."""
    report = error.to_report()
    log_event("command_failed", code=report.code, message=report.message)
    if getattr(args, "json", False):
        json.dump(report.to_dict(), sys.stdout, indent=2, sort_keys=True)
        sys.stdout.write("\n")
    else:
        sys.stderr.write(f"error: {report.message}\n")
        if report.hint:
            sys.stderr.write(f"hint:  {report.hint}\n")
        sys.stderr.write(f"code:  {report.code}\n")
    return int(error.exit_status)


if __name__ == "__main__":
    raise SystemExit(main())
