"""The handler for the carer courses that have run out."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_lapsed as view_render
from rotessa.domain import training_lapsed as lapsed_rules


def handle_training_lapsed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = lapsed_rules.training_lapsed(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.training_lapsed_table(report))
    return 0


register = common.report(
    "training-lapsed",
    "which carer courses have run out, and by how long",
    handle_training_lapsed,
    dates="as-of",
)
