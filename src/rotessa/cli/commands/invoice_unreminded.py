"""The handler for the invoices that fell due unchased."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_unreminded as view_render
from rotessa.domain import invoice_unreminded as chase_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unchased invoice report."""
    parser = common.add_window(
        actions,
        "invoice-unreminded",
        "which invoices fell due with no reminder sent",
        handle_invoice_unreminded,
    )
    common.add_csv(parser)


def handle_invoice_unreminded(ctx: CliContext, args: argparse.Namespace) -> int:
    report = chase_rules.invoice_unreminded(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "number": row.number,
                "funder_reference": row.funder_reference,
                "due_on": row.due_on.isoformat(),
                "days_late": row.days_late,
                "due_cents": row.due_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_unreminded_csv(report)
        if args.csv
        else view_render.invoice_unreminded_text(report),
    )
    return 0
