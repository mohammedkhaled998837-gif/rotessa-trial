"""The handler for the roster rolled forward.

It lives beside the other reporting handlers rather than in the module that registers
the report, because that module is close to the size this repository allows a file to
hold.
"""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import roster as roster_render
from rotessa.domain import roster_movement


def handle_client_movement(ctx: CliContext, args: argparse.Namespace) -> int:
    months = roster_movement.client_movement(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "opening": month.opening,
                "started": month.started,
                "ended": month.ended,
                "closing": month.closing,
            }
            for month in months
        ],
        roster_render.client_movement_csv(months)
        if args.csv
        else roster_render.client_movement_text(months),
    )
    return 0
