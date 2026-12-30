"""The handler for invoices written off past their total."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import write_off_over_total as view_render
from rotessa.domain import write_off_over_total as write_off_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the write off over total report."""
    parser = common.add_window(
        actions,
        "write-off-over-total",
        "which invoices were written off for more than they ask for",
        handle_write_off_over_total,
    )
    common.add_csv(parser)


def handle_write_off_over_total(ctx: CliContext, args: argparse.Namespace) -> int:
    report = write_off_rules.write_off_over_total(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "total_cents": row.total_cents,
                "written_off_cents": row.written_off_cents,
                "excess_cents": row.excess_cents,
            }
            for row in report.rows
        ],
        view_render.write_off_over_total_csv(report)
        if args.csv
        else view_render.write_off_over_total_text(report),
    )
    return 0
