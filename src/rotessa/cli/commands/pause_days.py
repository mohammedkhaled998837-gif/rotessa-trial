"""The handler for the days of care suspended."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pause_days as view_render
from rotessa.domain import pause_days as pause_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pause days report."""
    parser = common.add_window(
        actions,
        "pause-days",
        "how many days of care each month had suspended, and how many clients that touched",
        handle_pause_days,
    )
    common.add_csv(parser)


def handle_pause_days(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pause_rules.pause_days(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "pauses": month.pauses,
                "days": month.days,
                "clients": month.clients,
                "average_days": month.average_days,
            }
            for month in report.months
        ],
        view_render.pause_days_csv(report) if args.csv else view_render.pause_days_text(report),
    )
    return 0
