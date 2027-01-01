"""The handler for the payments with no reference."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_no_reference as view_render
from rotessa.domain import payment_no_reference as reference_rules


def handle_payment_no_reference(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reference_rules.payment_no_reference(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "payment_id": row.payment_id,
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "received_on": row.received_on.isoformat(),
                "amount_cents": row.amount_cents,
                "method": row.method,
            }
            for row in report.rows
        ],
        view_render.payment_no_reference_csv(report)
        if args.csv
        else view_render.payment_no_reference_text(report),
    )
    return 0


register = common.report(
    "payment-no-reference",
    "which payments received in a window carry no reference",
    handle_payment_no_reference,
    dates="window",
)
