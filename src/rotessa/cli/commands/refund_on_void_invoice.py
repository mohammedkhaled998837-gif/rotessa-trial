"""The handler for refunds sent back against a void invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refund_on_void_invoice as view_render
from rotessa.domain import refund_on_void_invoice as refund_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refund on void invoice report."""
    parser = common.add_window(
        actions,
        "refund-on-void-invoice",
        "which refunds went back against a void invoice",
        handle_refund_on_void_invoice,
    )
    common.add_csv(parser)


def handle_refund_on_void_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = refund_rules.refund_on_void_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "refund_id": row.refund_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "refunded_on": row.refunded_on.isoformat(),
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.refund_on_void_invoice_csv(report)
        if args.csv
        else view_render.refund_on_void_invoice_text(report),
    )
    return 0
