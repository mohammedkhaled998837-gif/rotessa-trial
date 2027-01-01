"""The handler for the length of the visits delivered."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_lengths as view_render
from rotessa.domain import visit_lengths as length_rules


def handle_visit_lengths(ctx: CliContext, args: argparse.Namespace) -> int:
    shape = length_rules.visit_lengths(ctx.database, start=args.start, end=args.end)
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
        view_render.visit_lengths_csv(shape) if args.csv else view_render.visit_lengths_text(shape),
    )
    return 0


register = common.report(
    "visit-lengths",
    "how long the visits delivered were",
    handle_visit_lengths,
    dates="window",
)
