"""The handler for the carer courses that have run out."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_lapsed as view_render
from rotessa.domain import training_lapsed as lapsed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training lapsed report."""
    parser = actions.add_parser(
        "training-lapsed", help="which carer courses have run out, and by how long"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_training_lapsed)


def handle_training_lapsed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = lapsed_rules.training_lapsed(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "course": row.course,
                "expired_on": row.expired_on.isoformat(),
                "lapsed_days": row.lapsed_days,
            }
            for row in report.rows
        ],
        view_render.training_lapsed_csv(report)
        if args.csv
        else view_render.training_lapsed_text(report),
    )
    return 0
