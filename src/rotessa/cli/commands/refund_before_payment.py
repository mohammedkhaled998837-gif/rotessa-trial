"""The handler for refunds that went back before the invoice was paid."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refund_before_payment as view_render
from rotessa.domain import refund_before_payment as refund_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refund before payment report."""
    parser = common.add_window(
        actions,
        "refund-before-payment",
        "which refunds went back before the invoice took any money",
        handle_refund_before_payment,
    )
    common.add_csv(parser)


def handle_refund_before_payment(ctx: CliContext, args: argparse.Namespace) -> int:
    report = refund_rules.refund_before_payment(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "refund_id": row.refund_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "refunded_on": row.refunded_on.isoformat(),
                "first_paid_on": row.first_paid_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.refund_before_payment_csv(report)
        if args.csv
        else view_render.refund_before_payment_text(report),
    )
    return 0
