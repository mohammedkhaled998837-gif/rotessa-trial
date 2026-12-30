"""The handler for what the agency paid an hour by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_hour_trend as view_render
from rotessa.domain import pay_hour_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay hour trend report."""
    parser = common.add_window(
        actions,
        "pay-hour-trend",
        "what the agency paid carers an hour, month by month, paid and unpaid read apart",
        handle_pay_hour_trend,
    )
    common.add_csv(parser)


def handle_pay_hour_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.pay_hour_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "minutes": month.minutes,
                "paid_minutes": month.paid_minutes,
                "amount_cents": month.amount_cents,
                "paid_cents": month.paid_cents,
                "rate_cents": month.rate_cents,
                "unpaid_cents": month.unpaid_cents,
            }
            for month in report.months
        ],
        view_render.pay_hour_trend_csv(report)
        if args.csv
        else view_render.pay_hour_trend_text(report),
    )
    return 0
