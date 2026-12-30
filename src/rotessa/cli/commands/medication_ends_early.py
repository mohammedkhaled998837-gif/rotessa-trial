"""The handler for the medicines that stop before they start."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_ends_early as view_render
from rotessa.domain import medication_ends_early as course_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication ends early report."""
    parser = actions.add_parser(
        "medication-ends-early", help="which medicines stop before the day they start"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_medication_ends_early)


def handle_medication_ends_early(ctx: CliContext, args: argparse.Namespace) -> int:
    report = course_rules.medication_ends_early(ctx.database)
    ctx.emit(
        [
            {
                "medication_id": row.medication_id,
                "client_reference": row.client_reference,
                "name": row.name,
                "starts_on": row.starts_on.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "days_backwards": row.days_backwards,
            }
            for row in report.rows
        ],
        view_render.medication_ends_early_csv(report)
        if args.csv
        else view_render.medication_ends_early_text(report),
    )
    return 0
