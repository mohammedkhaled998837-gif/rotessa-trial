"""The handler for the certificates with impossible dates."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_impossible_dates as view_render
from rotessa.domain import training_impossible_dates as date_rules


def handle_training_impossible_dates(ctx: CliContext, args: argparse.Namespace) -> int:
    report = date_rules.training_impossible_dates(ctx.database, as_of=ctx.clock.today())
    common.emit_table(ctx, args, view_render.training_impossible_dates_table(report))
    return 0


register = common.report(
    "training-impossible-dates",
    "which certificates carry a date that cannot be true",
    handle_training_impossible_dates,
)
