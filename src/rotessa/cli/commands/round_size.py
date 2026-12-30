"""The handler for how many visits make up a carer's day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import round_size as view_render
from rotessa.domain import round_size as round_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the round size report."""
    parser = common.add_window(
        actions, "round-size", "how many visits make up a carer's day", handle_round_size
    )
    common.add_csv(parser)


def handle_round_size(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = round_rules.round_size(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "days": row.days,
                "visits": row.visits,
                "visits_a_day": row.visits_a_day,
                "minutes_a_visit": row.minutes_a_visit,
            }
            for row in rows
        ],
        view_render.round_size_csv(rows) if args.csv else view_render.round_size_text(rows),
    )
    return 0
