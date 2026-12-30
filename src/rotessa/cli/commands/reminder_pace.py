"""The handler for how hard unpaid invoices were chased."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import reminder_pace as view_render
from rotessa.domain import reminder_pace as pace_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the reminder pace report."""
    parser = common.add_window(
        actions,
        "reminder-pace",
        "how many reminders each month sent, about how many invoices and by which route",
        handle_reminder_pace,
    )
    common.add_csv(parser)


def handle_reminder_pace(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pace_rules.reminder_pace(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "reminders": month.reminders,
                "invoices": month.invoices,
                "per_invoice": month.per_invoice,
                "channels": [
                    {"channel": channel, "reminders": count} for channel, count in month.channels
                ],
            }
            for month in report.months
        ],
        view_render.reminder_pace_csv(report)
        if args.csv
        else view_render.reminder_pace_text(report),
    )
    return 0
