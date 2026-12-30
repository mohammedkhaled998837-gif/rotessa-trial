"""The handler for the invoices that fell due before they were issued."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_due_before_issued as view_render
from rotessa.domain import invoice_due_before_issued as due_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice due before issued report."""
    parser = common.add_window(
        actions,
        "invoice-due-before-issued",
        "which invoices fell due before they were issued",
        handle_invoice_due_before_issued,
    )
    common.add_csv(parser)


def handle_invoice_due_before_issued(ctx: CliContext, args: argparse.Namespace) -> int:
    report = due_rules.invoice_due_before_issued(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "issued_on": row.issued_on.isoformat(),
                "due_on": row.due_on.isoformat(),
                "days_backwards": row.days_backwards,
                "amount_cents": row.amount_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_due_before_issued_csv(report)
        if args.csv
        else view_render.invoice_due_before_issued_text(report),
    )
    return 0
