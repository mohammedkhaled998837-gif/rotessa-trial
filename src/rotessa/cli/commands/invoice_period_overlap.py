"""The handler for the overlapping invoice periods."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_period_overlap as view_render
from rotessa.domain import invoice_period_overlap as period_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice period overlap report."""
    parser = actions.add_parser(
        "invoice-period-overlap",
        help="which live invoices for one funder claim overlapping days",
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_period_overlap)


def handle_invoice_period_overlap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = period_rules.invoice_period_overlap(ctx.database)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "first_number": row.first_number,
                "first_start": row.first_start.isoformat(),
                "first_end": row.first_end.isoformat(),
                "second_number": row.second_number,
                "second_start": row.second_start.isoformat(),
                "second_end": row.second_end.isoformat(),
                "claimed_cents": row.claimed_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_period_overlap_csv(report)
        if args.csv
        else view_render.invoice_period_overlap_text(report),
    )
    return 0
