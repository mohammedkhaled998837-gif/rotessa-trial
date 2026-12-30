"""The handler for how much pay the agency ran by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_run_trend as view_render
from rotessa.domain import pay_run_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay run trend report."""
    parser = common.add_window(
        actions,
        "pay-run-trend",
        "how much pay the agency ran, month by month",
        handle_pay_run_trend,
    )
    common.add_csv(parser)


def handle_pay_run_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.pay_run_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "runs": row.runs,
                "carers": row.carers,
                "minutes": row.minutes,
                "amount_cents": row.amount_cents,
                "voided_cents": row.voided_cents,
                "average_cents": row.average_cents,
            }
            for row in report.rows
        ],
        view_render.pay_run_trend_csv(report)
        if args.csv
        else view_render.pay_run_trend_text(report),
    )
    return 0
