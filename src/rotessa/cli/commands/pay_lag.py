"""The handler for how long carers wait to be paid."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_lag as view_render
from rotessa.domain import pay_lag as lag_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay lag report."""
    parser = common.add_window(
        actions, "pay-lag", "how long a carer waits to be paid", handle_pay_lag
    )
    common.add_csv(parser)


def handle_pay_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lag_rules.pay_lag(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "runs": month.runs,
                "paid": month.paid,
                "unpaid": month.unpaid,
                "average_days": month.average_days,
            }
            for month in report.months
        ],
        view_render.pay_lag_csv(report) if args.csv else view_render.pay_lag_text(report),
    )
    return 0
