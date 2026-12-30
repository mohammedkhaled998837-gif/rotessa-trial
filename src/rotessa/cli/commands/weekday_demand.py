"""The handler for the shape of the week."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import weekday_demand as view_render
from rotessa.domain import weekday_demand as demand_rules


def handle_weekday_demand(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = demand_rules.weekday_demand(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "weekday": row.weekday,
                "scheduled": row.scheduled,
                "covered": row.covered,
                "missed": row.missed,
                "cancelled": row.cancelled,
                "cover_bp": row.cover_bp,
            }
            for row in rows
        ],
        view_render.weekday_demand_csv(rows) if args.csv else view_render.weekday_demand_text(rows),
    )
    return 0
