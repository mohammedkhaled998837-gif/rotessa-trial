"""The handler for the carers with no pattern on file."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_no_pattern as view_render
from rotessa.domain import carer_no_pattern as pattern_rules


def handle_carer_no_pattern(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pattern_rules.carer_no_pattern(ctx.database)
    common.emit_table(ctx, args, view_render.carer_no_pattern_table(report))
    return 0


register = common.report(
    "carer-no-pattern",
    "which active carers have recorded no day they cannot work",
    handle_carer_no_pattern,
)
