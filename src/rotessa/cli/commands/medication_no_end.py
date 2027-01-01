"""The handler for the medicines with no end date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_no_end as view_render
from rotessa.domain import medication_no_end as end_rules


def handle_medication_no_end(ctx: CliContext, args: argparse.Namespace) -> int:
    report = end_rules.medication_no_end(ctx.database)
    common.emit_table(ctx, args, view_render.medication_no_end_table(report))
    return 0


register = common.report(
    "medication-no-end",
    "which medicines have no end date",
    handle_medication_no_end,
)
