"""The handler for the rota hours nobody was booked for."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import unassigned_hours as view_render
from rotessa.domain import unassigned_hours as hours_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unassigned hours report."""
    parser = common.add_window(
        actions,
        "unassigned-hours",
        "how many rota hours each month had nobody booked for, and what share of the month",
        handle_unassigned_hours,
    )
    common.add_csv(parser)


def handle_unassigned_hours(ctx: CliContext, args: argparse.Namespace) -> int:
    report = hours_rules.unassigned_hours(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "unassigned": month.unassigned,
                "minutes": month.minutes,
                "hours": round(month.hours, 2),
                "clients": month.clients,
                "visits": month.visits,
                "share": None if month.share is None else round(month.share, 3),
            }
            for month in report.months
        ],
        view_render.unassigned_hours_csv(report)
        if args.csv
        else view_render.unassigned_hours_text(report),
    )
    return 0
