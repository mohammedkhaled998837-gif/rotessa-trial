"""The handler for the carers past their next supervision."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_overdue as view_render
from rotessa.domain import supervision_overdue as overdue_rules


def handle_supervision_overdue(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = overdue_rules.supervision_overdue(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.supervision_overdue_table(report))
    return 0


register = common.report(
    "supervision-overdue",
    "which carers are past their next supervision, and by how long",
    handle_supervision_overdue,
    dates="as-of",
)
