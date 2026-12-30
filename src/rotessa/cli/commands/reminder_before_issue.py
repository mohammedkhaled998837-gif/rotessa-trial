"""The handler for reminders sent before the invoice existed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import reminder_before_issue as view_render
from rotessa.domain import reminder_before_issue as reminder_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the reminder before issue report."""
    parser = common.add_window(
        actions,
        "reminder-before-issue",
        "which reminders were sent before their invoice was issued",
        handle_reminder_before_issue,
    )
    common.add_csv(parser)


def handle_reminder_before_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reminder_rules.reminder_before_issue(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reminder_id": row.reminder_id,
                "number": row.number,
                "funder_reference": row.funder_reference,
                "sent_on": row.sent_on.isoformat(),
                "issued_on": row.issued_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.reminder_before_issue_csv(report)
        if args.csv
        else view_render.reminder_before_issue_text(report),
    )
    return 0
