"""The handler for what is held in open queries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_exposure as view_render
from rotessa.domain import dispute_exposure as exposure_rules


def handle_dispute_exposure(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = exposure_rules.dispute_exposure(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.dispute_exposure_table(report))
    return 0


register = common.report(
    "dispute-exposure",
    "what each contract is holding in open queries",
    handle_dispute_exposure,
    dates="as-of",
)
