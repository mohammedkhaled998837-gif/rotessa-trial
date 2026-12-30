"""The handler for the invoices with no issue date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_no_issue_date as view_render
from rotessa.domain import invoice_no_issue_date as issue_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the invoice no issue date report."""
    parser = actions.add_parser("invoice-no-issue-date", help="which invoices carry no issue date")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_invoice_no_issue_date)


def handle_invoice_no_issue_date(ctx: CliContext, args: argparse.Namespace) -> int:
    report = issue_rules.invoice_no_issue_date(ctx.database)
    ctx.emit(
        [
            {
                "number": row.number,
                "funder_reference": row.funder_reference,
                "state": row.state,
                "total_cents": row.total_cents,
                "outstanding_cents": row.outstanding_cents,
            }
            for row in report.rows
        ],
        view_render.invoice_no_issue_date_csv(report)
        if args.csv
        else view_render.invoice_no_issue_date_text(report),
    )
    return 0
