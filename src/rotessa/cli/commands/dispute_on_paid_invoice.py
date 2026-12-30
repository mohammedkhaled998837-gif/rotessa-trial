"""The handler for the disputes on paid invoices."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_on_paid_invoice as view_render
from rotessa.domain import dispute_on_paid_invoice as dispute_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute on paid invoice report."""
    parser = common.add_window(
        actions,
        "dispute-on-paid-invoice",
        "which disputes were opened on an invoice that is already paid",
        handle_dispute_on_paid_invoice,
    )
    common.add_csv(parser)


def handle_dispute_on_paid_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = dispute_rules.dispute_on_paid_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "dispute_id": row.dispute_id,
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "opened_on": row.opened_on.isoformat(),
                "amount_cents": row.amount_cents,
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.dispute_on_paid_invoice_csv(report)
        if args.csv
        else view_render.dispute_on_paid_invoice_text(report),
    )
    return 0
