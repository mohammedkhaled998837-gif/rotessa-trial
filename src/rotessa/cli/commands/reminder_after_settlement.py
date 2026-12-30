"""The handler for reminders sent on an invoice already paid."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import reminder_after_settlement as view_render
from rotessa.domain import reminder_after_settlement as reminder_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the reminder after settlement report."""
    parser = common.add_window(
        actions,
        "reminder-after-settlement",
        "which reminders chased an invoice the funder had already paid",
        handle_reminder_after_settlement,
    )
    common.add_csv(parser)


def handle_reminder_after_settlement(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reminder_rules.reminder_after_settlement(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reminder_id": row.reminder_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "sent_on": row.sent_on.isoformat(),
                "total_cents": row.total_cents,
                "received_cents": row.received_cents,
            }
            for row in report.rows
        ],
        view_render.reminder_after_settlement_csv(report)
        if args.csv
        else view_render.reminder_after_settlement_text(report),
    )
    return 0
