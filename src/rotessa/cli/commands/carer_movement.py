"""The handler for who joined the team by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_movement as view_render
from rotessa.domain import carer_movement as movement_rules


def handle_carer_movement(ctx: CliContext, args: argparse.Namespace) -> int:
    report = movement_rules.carer_movement(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    common.emit_table(ctx, args, view_render.carer_movement_table(report))
    return 0


register = common.report(
    "carer-movement",
    "who joined the team, month by month",
    handle_carer_movement,
    dates="window",
)
