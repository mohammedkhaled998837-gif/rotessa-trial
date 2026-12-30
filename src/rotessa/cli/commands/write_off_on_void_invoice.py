"""The handler for write-offs booked against a void invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import write_off_on_void_invoice as view_render
from rotessa.domain import write_off_on_void_invoice as write_off_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the write off on void invoice report."""
    parser = common.add_window(
        actions,
        "write-off-on-void-invoice",
        "which write-offs were booked against a void invoice",
        handle_write_off_on_void_invoice,
    )
    common.add_csv(parser)


def handle_write_off_on_void_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = write_off_rules.write_off_on_void_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "write_off_id": row.write_off_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "amount_cents": row.amount_cents,
                "written_off_on": row.written_off_on.isoformat(),
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.write_off_on_void_invoice_csv(report)
        if args.csv
        else view_render.write_off_on_void_invoice_text(report),
    )
    return 0
