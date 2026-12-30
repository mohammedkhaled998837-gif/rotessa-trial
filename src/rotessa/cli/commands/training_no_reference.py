"""The handler for the courses with no certificate number."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_no_reference as view_render
from rotessa.domain import training_no_reference as reference_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training no reference report."""
    parser = actions.add_parser(
        "training-no-reference", help="which courses carry no certificate number"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_training_no_reference)


def handle_training_no_reference(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reference_rules.training_no_reference(ctx.database)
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
        view_render.training_no_reference_csv(report)
        if args.csv
        else view_render.training_no_reference_text(report),
    )
    return 0
