"""The handler for the refunds on written-off invoices."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refund_after_write_off as view_render
from rotessa.domain import refund_after_write_off as refund_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refund after write off report."""
    parser = common.add_window(
        actions,
        "refund-after-write-off",
        "which refunds were sent on an invoice that was written off",
        handle_refund_after_write_off,
    )
    common.add_csv(parser)


def handle_refund_after_write_off(ctx: CliContext, args: argparse.Namespace) -> int:
    report = refund_rules.refund_after_write_off(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "refund_id": row.refund_id,
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "refunded_on": row.refunded_on.isoformat(),
                "amount_cents": row.amount_cents,
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.refund_after_write_off_csv(report)
        if args.csv
        else view_render.refund_after_write_off_text(report),
    )
    return 0
