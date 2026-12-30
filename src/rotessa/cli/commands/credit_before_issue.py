"""The handler for credits issued before their invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credit_before_issue as view_render
from rotessa.domain import credit_before_issue as credit_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credit before issue report."""
    parser = common.add_window(
        actions,
        "credit-before-issue",
        "which credits were issued before their invoice was",
        handle_credit_before_issue,
    )
    common.add_csv(parser)


def handle_credit_before_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    report = credit_rules.credit_before_issue(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "credit_id": row.credit_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "issued_on": row.issued_on.isoformat(),
                "invoice_issued_on": row.invoice_issued_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.credit_before_issue_csv(report)
        if args.csv
        else view_render.credit_before_issue_text(report),
    )
    return 0
