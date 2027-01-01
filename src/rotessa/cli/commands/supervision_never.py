"""The handler for the active carers nobody has supervised."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_never as view_render
from rotessa.domain import supervision_never as never_rules


def handle_supervision_never(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = never_rules.supervision_never(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.supervision_never_table(report))
    return 0


register = common.report(
    "supervision-never",
    "which active carers have no supervision on record",
    handle_supervision_never,
    dates="as-of",
)
