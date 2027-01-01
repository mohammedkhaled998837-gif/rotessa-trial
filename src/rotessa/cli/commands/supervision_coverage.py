"""The handler for how much of the team was supervised by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_coverage as view_render
from rotessa.domain import supervision_coverage as coverage_rules


def handle_supervision_coverage(ctx: CliContext, args: argparse.Namespace) -> int:
    report = coverage_rules.supervision_coverage(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    common.emit_table(ctx, args, view_render.supervision_coverage_table(report))
    return 0


register = common.report(
    "supervision-coverage",
    "how much of the team had a supervision conversation, month by month",
    handle_supervision_coverage,
    dates="window",
)
