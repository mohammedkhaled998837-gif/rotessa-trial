"""The handler for what an hour of paid care cost, month by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_rate_trend as view_render
from rotessa.domain import pay_rate_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay rate trend report."""
    parser = common.add_window(
        actions, "pay-rate-trend", "what an hour of paid care cost, month by month", handle_pay_rate
    )
    common.add_csv(parser)


def handle_pay_rate(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = trend_rules.pay_rate_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "lines": month.lines,
                "minutes": month.minutes,
                "amount_cents": month.amount_cents,
                "rate_cents": month.rate_cents,
            }
            for month in trend.months
        ],
        view_render.pay_rate_trend_csv(trend)
        if args.csv
        else view_render.pay_rate_trend_text(trend),
    )
    return 0
