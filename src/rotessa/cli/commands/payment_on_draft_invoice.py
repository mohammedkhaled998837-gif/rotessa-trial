"""The handler for payments received against a draft invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_on_draft_invoice as view_render
from rotessa.domain import payment_on_draft_invoice as payment_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment on draft invoice report."""
    parser = common.add_window(
        actions,
        "payment-on-draft-invoice",
        "which payments were received against a draft invoice",
        handle_payment_on_draft_invoice,
    )
    common.add_csv(parser)


def handle_payment_on_draft_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = payment_rules.payment_on_draft_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "payment_id": row.payment_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "received_on": row.received_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.payment_on_draft_invoice_csv(report)
        if args.csv
        else view_render.payment_on_draft_invoice_text(report),
    )
    return 0
