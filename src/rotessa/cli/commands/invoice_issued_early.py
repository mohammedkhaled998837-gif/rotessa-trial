"""The handler for the invoices issued before their period closed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_issued_early as view_render
from rotessa.domain import invoice_issued_early as issue_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice issued early report."""
    parser = common.add_window(
        actions,
        "invoice-issued-early",
        "which invoices went out before their billing period closed",
        handle_invoice_issued_early,
    )
    common.add_csv(parser)


def handle_invoice_issued_early(ctx: CliContext, args: argparse.Namespace) -> int:
    report = issue_rules.invoice_issued_early(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "issued_on": row.issued_on.isoformat(),
                "period_end": row.period_end.isoformat(),
                "days_early": row.days_early,
                "amount_cents": row.amount_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_issued_early_csv(report)
        if args.csv
        else view_render.invoice_issued_early_text(report),
    )
    return 0
