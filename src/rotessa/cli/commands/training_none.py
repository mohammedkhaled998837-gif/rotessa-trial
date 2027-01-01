"""The handler for the carers with no training at all."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_none as view_render
from rotessa.domain import training_none as none_rules


def handle_training_none(ctx: CliContext, args: argparse.Namespace) -> int:
    report = none_rules.training_none(ctx.database)
    common.emit_table(ctx, args, view_render.training_none_table(report))
    return 0


register = common.report(
    "training-none",
    "which active carers have no training on record at all",
    handle_training_none,
)
