"""The handler for the visits moved away from their plan line."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_moved_from_plan as view_render
from rotessa.domain import visit_moved_from_plan as move_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit moved from plan report."""
    parser = common.add_window(
        actions,
        "visit-moved-from-plan",
        "which visits no longer happen when their plan line says",
        handle_visit_moved_from_plan,
    )
    common.add_csv(parser)


def handle_visit_moved_from_plan(ctx: CliContext, args: argparse.Namespace) -> int:
    report = move_rules.visit_moved_from_plan(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "start_minute": row.start_minute,
                "end_minute": row.end_minute,
                "minutes": row.minutes,
                "planned_start": row.planned_start,
                "planned_end": row.planned_end,
                "planned_minutes": row.planned_minutes,
            }
            for row in report.rows
        ],
        view_render.visit_moved_from_plan_csv(report)
        if args.csv
        else view_render.visit_moved_from_plan_text(report),
    )
    return 0
