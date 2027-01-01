"""The handler for the overlapping absences."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_overlap as view_render
from rotessa.domain import absence_overlap as overlap_rules


def handle_absence_overlap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = overlap_rules.absence_overlap(ctx.database)
    common.emit_table(ctx, args, view_render.absence_overlap_table(report))
    return 0


register = common.report(
    "absence-overlap",
    "which carers are away twice on the same days",
    handle_absence_overlap,
)
