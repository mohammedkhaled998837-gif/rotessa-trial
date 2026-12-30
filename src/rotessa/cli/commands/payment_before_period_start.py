"""The handler for payments received before the period began."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_before_period_start as view_render
from rotessa.domain import payment_before_period_start as payment_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment before period start report."""
    parser = common.add_window(
        actions,
        "payment-before-period-start",
        "which payments were received before the period they settle began",
        handle_payment_before_period_start,
    )
    common.add_csv(parser)


def handle_payment_before_period_start(ctx: CliContext, args: argparse.Namespace) -> int:
    report = payment_rules.payment_before_period_start(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "payment_id": row.payment_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "received_on": row.received_on.isoformat(),
                "period_start": row.period_start.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.payment_before_period_start_csv(report)
        if args.csv
        else view_render.payment_before_period_start_text(report),
    )
    return 0
