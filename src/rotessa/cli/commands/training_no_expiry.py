"""The handler for the courses with no expiry date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_no_expiry as view_render
from rotessa.domain import training_no_expiry as expiry_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training no expiry report."""
    parser = actions.add_parser("training-no-expiry", help="which courses carry no expiry date")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_training_no_expiry)


def handle_training_no_expiry(ctx: CliContext, args: argparse.Namespace) -> int:
    report = expiry_rules.training_no_expiry(ctx.database)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "course": row.course,
                "completed_on": row.completed_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.training_no_expiry_csv(report)
        if args.csv
        else view_render.training_no_expiry_text(report),
    )
    return 0
