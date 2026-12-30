"""The handler for reminders sent before the period ended."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import reminder_before_period_end as view_render
from rotessa.domain import reminder_before_period_end as reminder_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the reminder before period end report."""
    parser = common.add_window(
        actions,
        "reminder-before-period-end",
        "which reminders were sent before the period they bill had ended",
        handle_reminder_before_period_end,
    )
    common.add_csv(parser)


def handle_reminder_before_period_end(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reminder_rules.reminder_before_period_end(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reminder_id": row.reminder_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "sent_on": row.sent_on.isoformat(),
                "period_end": row.period_end.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.reminder_before_period_end_csv(report)
        if args.csv
        else view_render.reminder_before_period_end_text(report),
    )
    return 0
