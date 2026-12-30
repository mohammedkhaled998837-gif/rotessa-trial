"""The handler for the repeated payments."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_duplicate as view_render
from rotessa.domain import payment_duplicate as duplicate_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment duplicate report."""
    parser = common.add_window(
        actions,
        "payment-duplicate",
        "which invoices took the same money more than once on one day",
        handle_payment_duplicate,
    )
    common.add_csv(parser)


def handle_payment_duplicate(ctx: CliContext, args: argparse.Namespace) -> int:
    report = duplicate_rules.payment_duplicate(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "received_on": row.received_on.isoformat(),
                "amount_cents": row.amount_cents,
                "payments": row.payments,
            }
            for row in report.rows
        ],
        view_render.payment_duplicate_csv(report)
        if args.csv
        else view_render.payment_duplicate_text(report),
    )
    return 0
