"""The handler for what each funder's hour was worth."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import funder_rate_trend as view_render
from rotessa.domain import funder_rate_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funder rate trend report."""
    parser = common.add_window(
        actions,
        "funder-rate-trend",
        "what each funder's hour was worth, month by month",
        handle_rate,
    )
    common.add_csv(parser)


def handle_rate(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = trend_rules.funder_rate_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "funder": row.funder_reference,
                "minutes": row.minutes,
                "amount_cents": row.amount_cents,
                "rate_cents": row.rate_cents,
            }
            for row in trend.rows
        ],
        view_render.funder_rate_trend_csv(trend)
        if args.csv
        else view_render.funder_rate_trend_text(trend),
    )
    return 0
