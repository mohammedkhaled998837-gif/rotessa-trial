"""The handler for the unbilled stretches between invoices."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_period_gap as view_render
from rotessa.domain import invoice_period_gap as gap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice period gap report."""
    parser = actions.add_parser(
        "invoice-period-gap", help="which days between two invoices were never billed"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_period_gap)


def handle_invoice_period_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.invoice_period_gap(ctx.database)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "before_number": row.before_number,
                "before_end": row.before_end.isoformat(),
                "after_number": row.after_number,
                "after_start": row.after_start.isoformat(),
                "days": row.days,
            }
            for row in report.rows
        ],
        view_render.invoice_period_gap_csv(report)
        if args.csv
        else view_render.invoice_period_gap_text(report),
    )
    return 0
