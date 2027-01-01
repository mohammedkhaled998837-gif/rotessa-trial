"""The handler for the disputes on paid invoices."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_on_paid_invoice as view_render
from rotessa.domain import dispute_on_paid_invoice as dispute_rules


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


register = common.report(
    "dispute-on-paid-invoice",
    "which disputes were opened on an invoice that is already paid",
    handle_dispute_on_paid_invoice,
    dates="window",
)
