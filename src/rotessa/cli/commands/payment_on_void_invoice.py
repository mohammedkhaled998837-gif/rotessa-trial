"""The handler for the money taken on withdrawn invoices."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_on_void_invoice as view_render
from rotessa.domain import payment_on_void_invoice as void_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment on void invoice report."""
    parser = common.add_window(
        actions,
        "payment-on-void-invoice",
        "which payments were taken against an invoice that was withdrawn",
        handle_payment_on_void_invoice,
    )
    common.add_csv(parser)


def handle_payment_on_void_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = void_rules.payment_on_void_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "payment_id": row.payment_id,
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "received_on": row.received_on.isoformat(),
                "amount_cents": row.amount_cents,
                "method": row.method,
            }
            for row in report.rows
        ],
        view_render.payment_on_void_invoice_csv(report)
        if args.csv
        else view_render.payment_on_void_invoice_text(report),
    )
    return 0
