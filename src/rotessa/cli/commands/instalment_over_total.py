"""The handler for invoices whose instalments add up to too much."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import instalment_over_total as view_render
from rotessa.domain import instalment_over_total as instalment_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the instalment over total report."""
    parser = common.add_window(
        actions,
        "instalment-over-total",
        "which instalment schedules ask for more than their invoice",
        handle_instalment_over_total,
    )
    common.add_csv(parser)


def handle_instalment_over_total(ctx: CliContext, args: argparse.Namespace) -> int:
    report = instalment_rules.instalment_over_total(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_id": row.invoice_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "total_cents": row.total_cents,
                "scheduled_cents": row.scheduled_cents,
                "excess_cents": row.excess_cents,
            }
            for row in report.rows
        ],
        view_render.instalment_over_total_csv(report)
        if args.csv
        else view_render.instalment_over_total_text(report),
    )
    return 0
