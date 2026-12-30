"""The handler for how long carers waited to be paid."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_lag_trend as view_render
from rotessa.domain import pay_lag_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay lag trend report."""
    parser = common.add_window(
        actions,
        "pay-lag-trend",
        "how long a carer waited to be paid, month by month, and what is still owed",
        handle_pay_lag_trend,
    )
    common.add_csv(parser)


def handle_pay_lag_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.pay_lag_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "lines": month.lines,
                "paid": month.paid,
                "average_wait_days": month.average_wait,
                "longest_wait_days": month.longest_wait,
                "unpaid": month.unpaid,
                "unpaid_cents": month.unpaid_cents,
            }
            for month in report.months
        ],
        view_render.pay_lag_trend_csv(report)
        if args.csv
        else view_render.pay_lag_trend_text(report),
    )
    return 0
