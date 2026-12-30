"""The handler for invoices whose instalments add up to too little."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import instalment_under_total as view_render
from rotessa.domain import instalment_under_total as instalment_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the instalment under total report."""
    parser = common.add_window(
        actions,
        "instalment-under-total",
        "which instalment schedules leave a balance behind",
        handle_instalment_under_total,
    )
    common.add_csv(parser)


def handle_instalment_under_total(ctx: CliContext, args: argparse.Namespace) -> int:
    report = instalment_rules.instalment_under_total(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "total_cents": row.total_cents,
                "scheduled_cents": row.scheduled_cents,
                "short_cents": row.short_cents,
            }
            for row in report.rows
        ],
        view_render.instalment_under_total_csv(report)
        if args.csv
        else view_render.instalment_under_total_text(report),
    )
    return 0
