"""The handler for the periods billed twice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_duplicate_period as view_render
from rotessa.domain import invoice_duplicate_period as period_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice duplicate period report."""
    parser = actions.add_parser(
        "invoice-duplicate-period", help="which funders were billed twice for the same period"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_duplicate_period)


def handle_invoice_duplicate_period(ctx: CliContext, args: argparse.Namespace) -> int:
    report = period_rules.invoice_duplicate_period(ctx.database)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "invoices": row.invoices,
                "numbers": row.numbers,
                "claimed_cents": row.claimed_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_duplicate_period_csv(report)
        if args.csv
        else view_render.invoice_duplicate_period_text(report),
    )
    return 0
