"""The handler for the medicines with no end date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_no_end as view_render
from rotessa.domain import medication_no_end as end_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication no end report."""
    parser = actions.add_parser("medication-no-end", help="which medicines have no end date")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_medication_no_end)


def handle_medication_no_end(ctx: CliContext, args: argparse.Namespace) -> int:
    report = end_rules.medication_no_end(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "name": row.name,
                "dose": row.dose,
                "starts_on": row.starts_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.medication_no_end_csv(report)
        if args.csv
        else view_render.medication_no_end_text(report),
    )
    return 0
