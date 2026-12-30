"""The handler for the pay lines paid under the carer's rate."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_under_rate as view_render
from rotessa.domain import pay_under_rate as short_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay under rate report."""
    parser = common.add_window(
        actions,
        "pay-under-rate",
        "which pay lines paid a carer less than their own rate, and by how much",
        handle_pay_under_rate,
    )
    common.add_csv(parser)


def handle_pay_under_rate(ctx: CliContext, args: argparse.Namespace) -> int:
    report = short_rules.pay_under_rate(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "minutes": row.minutes,
                "paid_cents": row.paid_cents,
                "expected_cents": row.expected_cents,
                "short_cents": row.short_cents,
            }
            for row in report.rows
        ],
        view_render.pay_under_rate_csv(report)
        if args.csv
        else view_render.pay_under_rate_text(report),
    )
    return 0
