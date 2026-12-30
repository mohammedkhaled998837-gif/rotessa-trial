"""The handler for the complaints nobody has answered."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_unanswered as view_render
from rotessa.domain import complaint_unanswered as unanswered_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint unanswered report."""
    parser = actions.add_parser(
        "complaint-unanswered", help="which complaints have no answer, and how long they waited"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_complaint_unanswered)


def handle_complaint_unanswered(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = unanswered_rules.complaint_unanswered(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "received_on": row.received_on.isoformat(),
                "raised_by": row.raised_by,
                "acknowledged": row.acknowledged,
                "waiting_days": row.waiting_days,
            }
            for row in report.rows
        ],
        view_render.complaint_unanswered_csv(report)
        if args.csv
        else view_render.complaint_unanswered_text(report),
    )
    return 0
