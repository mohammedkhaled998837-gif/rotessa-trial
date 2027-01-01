"""The handler for the contracted hours against the delivered ones."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_hours_gap as view_render
from rotessa.domain import carer_hours_gap as gap_rules


def handle_carer_hours_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.carer_hours_gap(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    common.emit_table(ctx, args, view_render.carer_hours_gap_table(report))
    return 0


register = common.report(
    "carer-hours-gap",
    "the hours the team was contracted for against the hours it delivered",
    handle_carer_hours_gap,
    dates="window",
)
