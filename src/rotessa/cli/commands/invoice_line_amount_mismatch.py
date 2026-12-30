"""The handler for invoice lines that do not match their own rate."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_line_amount_mismatch as view_render
from rotessa.domain import invoice_line_amount_mismatch as line_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice line amount mismatch report."""
    parser = common.add_window(
        actions,
        "invoice-line-amount-mismatch",
        "which invoice lines are not their minutes at their own rate",
        handle_invoice_line_amount_mismatch,
    )
    common.add_csv(parser)


def handle_invoice_line_amount_mismatch(ctx: CliContext, args: argparse.Namespace) -> int:
    report = line_rules.invoice_line_amount_mismatch(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "line_id": row.line_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "client_reference": row.client_reference,
                "minutes": row.minutes,
                "rate_cents": row.rate_cents,
                "amount_cents": row.amount_cents,
                "expected_cents": row.expected_cents,
                "difference_cents": row.difference_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_line_amount_mismatch_csv(report)
        if args.csv
        else view_render.invoice_line_amount_mismatch_text(report),
    )
    return 0
