"""The handler for credits issued on a paid invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credit_after_payment as view_render
from rotessa.domain import credit_after_payment as credit_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credit after payment report."""
    parser = common.add_window(
        actions,
        "credit-after-payment",
        "which credits were issued on an invoice already paid in full",
        handle_credit_after_payment,
    )
    common.add_csv(parser)


def handle_credit_after_payment(ctx: CliContext, args: argparse.Namespace) -> int:
    report = credit_rules.credit_after_payment(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "credit_id": row.credit_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "issued_on": row.issued_on.isoformat(),
                "received_cents": row.received_cents,
                "total_cents": row.total_cents,
            }
            for row in report.rows
        ],
        view_render.credit_after_payment_csv(report)
        if args.csv
        else view_render.credit_after_payment_text(report),
    )
    return 0
