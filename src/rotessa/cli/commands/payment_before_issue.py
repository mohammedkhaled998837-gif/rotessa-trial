"""The handler for the money that arrived before the invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_before_issue as view_render
from rotessa.domain import payment_before_issue as issue_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment before issue report."""
    parser = common.add_window(
        actions,
        "payment-before-issue",
        "which payments arrived before the invoice they are against was issued",
        handle_payment_before_issue,
    )
    common.add_csv(parser)


def handle_payment_before_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    report = issue_rules.payment_before_issue(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "payment_id": row.payment_id,
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "received_on": row.received_on.isoformat(),
                "issued_on": row.issued_on.isoformat(),
                "amount_cents": row.amount_cents,
            }
            for row in report.rows
        ],
        view_render.payment_before_issue_csv(report)
        if args.csv
        else view_render.payment_before_issue_text(report),
    )
    return 0
