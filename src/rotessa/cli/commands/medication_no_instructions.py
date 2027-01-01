"""The handler for the medicines with no instructions."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_no_instructions as view_render
from rotessa.domain import medication_no_instructions as instruction_rules


def handle_medication_no_instructions(ctx: CliContext, args: argparse.Namespace) -> int:
    report = instruction_rules.medication_no_instructions(ctx.database)
    common.emit_table(ctx, args, view_render.medication_no_instructions_table(report))
    return 0


register = common.report(
    "medication-no-instructions",
    "which medicines carry no instructions",
    handle_medication_no_instructions,
)
