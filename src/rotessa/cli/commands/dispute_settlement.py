"""The handler for how long funder queries were held."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_settlement as view_render
from rotessa.domain import dispute_settlement as settlement_rules


def handle_dispute_settlement(ctx: CliContext, args: argparse.Namespace) -> int:
    report = settlement_rules.dispute_settlement(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "settled": month.settled,
                "amount_cents": month.amount_cents,
                "average_wait_days": month.average_wait,
                "longest_wait_days": month.longest_wait,
            }
            for month in report.months
        ],
        view_render.dispute_settlement_csv(report)
        if args.csv
        else view_render.dispute_settlement_text(report),
    )
    return 0


register = common.report(
    "dispute-settlement",
    "how long funders held money in queries, and what each month released",
    handle_dispute_settlement,
    dates="window",
)
