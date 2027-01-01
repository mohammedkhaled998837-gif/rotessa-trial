"""The handler for which funder's money arrives, month by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_cash_trend as view_render
from rotessa.domain import funder_cash_trend as trend_rules


def handle_cash(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = trend_rules.funder_cash_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "funder": row.funder_reference,
                "amount_cents": row.amount_cents,
            }
            for row in trend.rows
        ],
        view_render.funder_cash_trend_csv(trend)
        if args.csv
        else view_render.funder_cash_trend_text(trend),
    )
    return 0


register = common.report(
    "funder-cash-trend",
    "which funder's money arrives, month by month",
    handle_cash,
    dates="window",
)
