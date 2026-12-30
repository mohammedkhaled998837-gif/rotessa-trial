"""The handler for instalments still scheduled on a void invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import instalment_on_void_invoice as view_render
from rotessa.domain import instalment_on_void_invoice as instalment_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the instalment on void invoice report."""
    parser = common.add_window(
        actions,
        "instalment-on-void-invoice",
        "which instalments are still scheduled on a void invoice",
        handle_instalment_on_void_invoice,
    )
    common.add_csv(parser)


def handle_instalment_on_void_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = instalment_rules.instalment_on_void_invoice(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "instalment_id": row.instalment_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "sequence": row.sequence,
                "amount_cents": row.amount_cents,
                "due_on": row.due_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.instalment_on_void_invoice_csv(report)
        if args.csv
        else view_render.instalment_on_void_invoice_text(report),
    )
    return 0
