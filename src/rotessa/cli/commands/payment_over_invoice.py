"""The handler for invoices that took more than they ask for."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_over_invoice as view_render
from rotessa.domain import payment_over_invoice as over_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment over invoice report."""
    parser = common.add_window(
        actions,
        "payment-over-invoice",
        "which invoices took more money than they ask for",
        handle_payment_over_invoice,
    )
    common.add_csv(parser)


def handle_payment_over_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = over_rules.payment_over_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "total_cents": row.total_cents,
                "received_cents": row.received_cents,
                "excess_cents": row.excess_cents,
            }
            for row in report.rows
        ],
        view_render.payment_over_invoice_csv(report)
        if args.csv
        else view_render.payment_over_invoice_text(report),
    )
    return 0
