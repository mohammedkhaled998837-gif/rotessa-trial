"""The handler for the invoices with no due date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_no_due as view_render
from rotessa.domain import invoice_no_due as due_rules


def handle_invoice_no_due(ctx: CliContext, args: argparse.Namespace) -> int:
    report = due_rules.invoice_no_due(ctx.database)
    ctx.emit(
        [
            {
                "number": row.number,
                "funder_reference": row.funder_reference,
                "issued_on": None if row.issued_on is None else row.issued_on.isoformat(),
                "total_cents": row.total_cents,
                "outstanding_cents": row.outstanding_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_no_due_csv(report)
        if args.csv
        else view_render.invoice_no_due_text(report),
    )
    return 0


register = common.report(
    "invoice-no-due",
    "which invoices carry no due date",
    handle_invoice_no_due,
)
