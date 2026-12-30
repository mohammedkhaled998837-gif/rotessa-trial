"""The handler for the certificates with impossible dates."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_impossible_dates as view_render
from rotessa.domain import training_impossible_dates as date_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training impossible dates report."""
    parser = actions.add_parser(
        "training-impossible-dates",
        help="which certificates carry a date that cannot be true",
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_training_impossible_dates)


def handle_training_impossible_dates(ctx: CliContext, args: argparse.Namespace) -> int:
    report = date_rules.training_impossible_dates(ctx.database, as_of=ctx.clock.today())
    ctx.emit(
        [
            {
                "training_id": row.training_id,
                "carer_reference": row.carer_reference,
                "course": row.course,
                "completed_on": row.completed_on.isoformat(),
                "expires_on": "" if row.expires_on is None else row.expires_on.isoformat(),
                "problem": row.what_is_wrong,
            }
            for row in report.rows
        ],
        view_render.training_impossible_dates_csv(report)
        if args.csv
        else view_render.training_impossible_dates_text(report),
    )
    return 0
