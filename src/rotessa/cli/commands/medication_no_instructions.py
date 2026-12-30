"""The handler for the medicines with no instructions."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_no_instructions as view_render
from rotessa.domain import medication_no_instructions as instruction_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication no instructions report."""
    parser = actions.add_parser(
        "medication-no-instructions", help="which medicines carry no instructions"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_medication_no_instructions)


def handle_medication_no_instructions(ctx: CliContext, args: argparse.Namespace) -> int:
    report = instruction_rules.medication_no_instructions(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "name": row.name,
                "dose": row.dose,
                "due_minute": row.due_minute,
                "starts_on": row.starts_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.medication_no_instructions_csv(report)
        if args.csv
        else view_render.medication_no_instructions_text(report),
    )
    return 0
