"""The handler for the issued invoices with nothing on them."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_no_lines as view_render
from rotessa.domain import invoice_no_lines as empty_rules


def handle_invoice_no_lines(ctx: CliContext, args: argparse.Namespace) -> int:
    report = empty_rules.invoice_no_lines(ctx.database)
    ctx.emit(
        [
            {
                "number": row.number,
                "funder_reference": row.funder_reference,
                "issued_on": None if row.issued_on is None else row.issued_on.isoformat(),
                "total_cents": row.total_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_no_lines_csv(report)
        if args.csv
        else view_render.invoice_no_lines_text(report),
    )
    return 0


register = common.report(
    "invoice-no-lines",
    "which issued invoices carry no lines",
    handle_invoice_no_lines,
)
