"""The handler for the shape of the day in care."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import time_of_day as view_render
from rotessa.domain import time_of_day as day_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the time of day report."""
    parser = common.add_window(
        actions, "time-of-day", "the shape of the day in visits", handle_time_of_day
    )
    common.add_csv(parser)


def handle_time_of_day(ctx: CliContext, args: argparse.Namespace) -> int:
    shape = day_rules.time_of_day(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "band": band.band,
                "visits": band.visits,
                "minutes": band.minutes,
                "share_bp": shape.share_bp(band),
            }
            for band in shape.bands
        ],
        view_render.time_of_day_csv(shape.bands, shape)
        if args.csv
        else view_render.time_of_day_text(shape),
    )
    return 0
