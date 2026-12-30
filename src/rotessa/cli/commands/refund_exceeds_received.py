"""The handler for the refunds beyond what was received."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refund_exceeds_received as view_render
from rotessa.domain import refund_exceeds_received as refund_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refund exceeds received report."""
    parser = common.add_window(
        actions,
        "refund-exceeds-received",
        "which invoices gave back more than they took in",
        handle_refund_exceeds_received,
    )
    common.add_csv(parser)


def handle_refund_exceeds_received(ctx: CliContext, args: argparse.Namespace) -> int:
    report = refund_rules.refund_exceeds_received(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_reference": row.invoice_reference,
                "funder_reference": row.funder_reference,
                "received_cents": row.received_cents,
                "refunded_cents": row.refunded_cents,
                "over_cents": row.over_cents,
                "last_refund_on": row.last_refund_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.refund_exceeds_received_csv(report)
        if args.csv
        else view_render.refund_exceeds_received_text(report),
    )
    return 0
