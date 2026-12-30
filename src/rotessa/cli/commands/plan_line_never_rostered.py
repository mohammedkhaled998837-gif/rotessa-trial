"""The handler for the agreed care that never reached the rota."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_line_never_rostered as view_render
from rotessa.domain import plan_line_never_rostered as line_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan line never rostered report."""
    parser = common.add_window(
        actions,
        "plan-line-never-rostered",
        "which agreed plan lines put nothing on the rota",
        handle_plan_line_never_rostered,
    )
    common.add_csv(parser)


def handle_plan_line_never_rostered(ctx: CliContext, args: argparse.Namespace) -> int:
    report = line_rules.plan_line_never_rostered(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "plan_version": row.plan_version,
                "weekday": row.weekday,
                "start_minute": row.start_minute,
                "minutes": row.minutes,
                "task": row.task,
                "weeks": row.weeks,
            }
            for row in report.rows
        ],
        view_render.plan_line_never_rostered_csv(report)
        if args.csv
        else view_render.plan_line_never_rostered_text(report),
    )
    return 0
