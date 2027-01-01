"""The handler for the courses with no certificate number."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_no_reference as view_render
from rotessa.domain import training_no_reference as reference_rules


def handle_training_no_reference(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reference_rules.training_no_reference(ctx.database)
    common.emit_table(ctx, args, view_render.training_no_reference_table(report))
    return 0


register = common.report(
    "training-no-reference",
    "which courses carry no certificate number",
    handle_training_no_reference,
)
