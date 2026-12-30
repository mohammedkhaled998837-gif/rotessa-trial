"""The handler for the visits that began before their window opened."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import early_start as view_render
from rotessa.domain import early_start as early_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the early start report."""
    parser = common.add_window(
        actions,
        "early-start",
        "which visits began before their window opened",
        handle_early_start,
    )
    common.add_csv(parser)


def handle_early_start(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = early_rules.early_starts(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "carer_reference": row.carer_reference,
                "visit_date": row.visit_date.isoformat(),
                "window": row.window,
                "started_at_minute": row.started_at_minute,
                "early_minutes": row.early_minutes,
            }
            for row in rows
        ],
        view_render.early_start_csv(rows) if args.csv else view_render.early_start_text(rows),
    )
    return 0
