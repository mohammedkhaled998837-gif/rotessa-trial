"""The handler for reminders sent about a void invoice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import reminder_on_void_invoice as view_render
from rotessa.domain import reminder_on_void_invoice as reminder_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the reminder on void invoice report."""
    parser = common.add_window(
        actions,
        "reminder-on-void-invoice",
        "which reminders chased an invoice that was voided",
        handle_reminder_on_void_invoice,
    )
    common.add_csv(parser)


def handle_reminder_on_void_invoice(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reminder_rules.reminder_on_void_invoice(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reminder_id": row.reminder_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "sent_on": row.sent_on.isoformat(),
                "total_cents": row.total_cents,
            }
            for row in report.rows
        ],
        view_render.reminder_on_void_invoice_csv(report)
        if args.csv
        else view_render.reminder_on_void_invoice_text(report),
    )
    return 0
