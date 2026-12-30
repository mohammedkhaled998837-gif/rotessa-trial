"""The handler for the hours lost to cancelled visits."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import cancellation_hours as view_render
from rotessa.domain import cancellation_hours as hours_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the cancellation hours report."""
    parser = common.add_window(
        actions,
        "cancellation-hours",
        "how many visit hours each month lost to cancellation, and how much of the rota that was",
        handle_cancellation_hours,
    )
    common.add_csv(parser)


def handle_cancellation_hours(ctx: CliContext, args: argparse.Namespace) -> int:
    report = hours_rules.cancellation_hours(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "cancelled": month.cancelled,
                "minutes": month.minutes,
                "hours": round(month.hours, 2),
                "clients": month.clients,
                "visits": month.visits,
                "share": None if month.share is None else round(month.share, 3),
            }
            for month in report.months
        ],
        view_render.cancellation_hours_csv(report)
        if args.csv
        else view_render.cancellation_hours_text(report),
    )
    return 0
