"""The handler for the credits issued on withdrawn invoices."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credit_on_void_invoice as view_render
from rotessa.domain import credit_on_void_invoice as credit_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credit on void invoice report."""
    parser = common.add_window(
        actions,
        "credit-on-void-invoice",
        "which credit notes were issued against an invoice that was withdrawn",
        handle_credit_on_void_invoice,
    )
    common.add_csv(parser)


def handle_credit_on_void_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = credit_rules.credit_on_void_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "credit_id": row.credit_id,
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "issued_on": row.issued_on.isoformat(),
                "amount_cents": row.amount_cents,
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.credit_on_void_invoice_csv(report)
        if args.csv
        else view_render.credit_on_void_invoice_text(report),
    )
    return 0
