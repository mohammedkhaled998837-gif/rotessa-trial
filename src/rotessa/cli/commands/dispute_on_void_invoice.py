"""The handler for disputes opened on a void invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_on_void_invoice as view_render
from rotessa.domain import dispute_on_void_invoice as dispute_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute on void invoice report."""
    parser = common.add_window(
        actions,
        "dispute-on-void-invoice",
        "which queries are held against a void invoice",
        handle_dispute_on_void_invoice,
    )
    common.add_csv(parser)


def handle_dispute_on_void_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = dispute_rules.dispute_on_void_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "dispute_id": row.dispute_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "opened_on": row.opened_on.isoformat(),
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.dispute_on_void_invoice_csv(report)
        if args.csv
        else view_render.dispute_on_void_invoice_text(report),
    )
    return 0
