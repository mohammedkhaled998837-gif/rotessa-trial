"""The handler for the client risk reviews past due."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import risk_review_lapsed as view_render
from rotessa.domain import risk_review_lapsed as lapsed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the risk review lapsed report."""
    parser = actions.add_parser(
        "risk-review-lapsed", help="which client risk reviews are past their date, and by how long"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_risk_review_lapsed)


def handle_risk_review_lapsed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = lapsed_rules.risk_review_lapsed(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "kind": row.kind,
                "level": row.level,
                "review_due_on": row.review_due_on.isoformat(),
                "overdue_days": row.overdue_days,
            }
            for row in report.rows
        ],
        view_render.risk_review_lapsed_csv(report)
        if args.csv
        else view_render.risk_review_lapsed_text(report),
    )
    return 0
