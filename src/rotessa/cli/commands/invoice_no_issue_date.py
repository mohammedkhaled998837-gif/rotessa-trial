"""The handler for the invoices with no issue date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import invoice_no_issue_date as view_render
from rotessa.domain import invoice_no_issue_date as issue_rules


def handle_invoice_no_issue_date(ctx: CliContext, args: argparse.Namespace) -> int:
    report = issue_rules.invoice_no_issue_date(ctx.database)
    common.emit_table(ctx, args, view_render.invoice_no_issue_date_table(report))
    return 0


register = common.report(
    "invoice-no-issue-date",
    "which invoices carry no issue date",
    handle_invoice_no_issue_date,
)
