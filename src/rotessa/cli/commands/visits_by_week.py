"""The handler for the volume of care week by week."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visits_by_week as view_render
from rotessa.domain import visits_by_week as volume_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the weekly volume report."""
    parser = common.add_window(
        actions, "visits-by-week", "the volume of care week by week", handle_visits_by_week
    )
    common.add_csv(parser)


def handle_visits_by_week(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = volume_rules.visits_by_week(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "week_of": row.week_start.isoformat(),
                "scheduled": row.scheduled,
                "covered": row.covered,
                "missed": row.missed,
                "cancelled": row.cancelled,
                "cover_bp": row.cover_bp,
            }
            for row in rows
        ],
        view_render.visits_by_week_csv(rows) if args.csv else view_render.visits_by_week_text(rows),
    )
    return 0
