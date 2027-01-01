"""The handler for the courses with no expiry date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_no_expiry as view_render
from rotessa.domain import training_no_expiry as expiry_rules


def handle_training_no_expiry(ctx: CliContext, args: argparse.Namespace) -> int:
    report = expiry_rules.training_no_expiry(ctx.database)
    common.emit_table(ctx, args, view_render.training_no_expiry_table(report))
    return 0


register = common.report(
    "training-no-expiry",
    "which courses carry no expiry date",
    handle_training_no_expiry,
)
