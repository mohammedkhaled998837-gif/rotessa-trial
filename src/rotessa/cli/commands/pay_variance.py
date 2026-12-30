"""The handler for what a pay run paid for against the care delivered."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_variance as view_render
from rotessa.domain import pay_variance as variance_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay variance report."""
    parser = common.add_window(
        actions,
        "pay-variance",
        "what a pay run paid for against the care behind it",
        handle_pay_variance,
    )
    common.add_csv(parser)


def handle_pay_variance(ctx: CliContext, args: argparse.Namespace) -> int:
    report = variance_rules.pay_variance(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "paid_minutes": row.paid_minutes,
                "delivered_minutes": row.delivered_minutes,
                "gap_minutes": row.gap_minutes,
                "amount_cents": row.amount_cents,
                "delivered_cents": row.delivered_cents,
                "gap_cents": row.gap_cents,
            }
            for row in report.rows
        ],
        view_render.pay_variance_csv(report) if args.csv else view_render.pay_variance_text(report),
    )
    return 0
