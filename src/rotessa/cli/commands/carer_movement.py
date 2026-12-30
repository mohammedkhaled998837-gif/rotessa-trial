"""The handler for who joined the team by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_movement as view_render
from rotessa.domain import carer_movement as movement_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer movement report."""
    parser = common.add_window(
        actions, "carer-movement", "who joined the team, month by month", handle_carer_movement
    )
    common.add_csv(parser)


def handle_carer_movement(ctx: CliContext, args: argparse.Namespace) -> int:
    report = movement_rules.carer_movement(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "joined": row.joined,
                "on_books": row.on_books,
            }
            for row in report.rows
        ],
        view_render.carer_movement_csv(report)
        if args.csv
        else view_render.carer_movement_text(report),
    )
    return 0
