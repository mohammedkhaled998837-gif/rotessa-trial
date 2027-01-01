"""The handler for the medicines that stop before they start."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_ends_early as view_render
from rotessa.domain import medication_ends_early as course_rules


def handle_medication_ends_early(ctx: CliContext, args: argparse.Namespace) -> int:
    report = course_rules.medication_ends_early(ctx.database)
    common.emit_table(ctx, args, view_render.medication_ends_early_table(report))
    return 0


register = common.report(
    "medication-ends-early",
    "which medicines stop before the day they start",
    handle_medication_ends_early,
)
