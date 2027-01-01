"""The handler for the promised incident actions past their day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import action_overdue as view_render
from rotessa.domain import action_overdue as overdue_rules


def handle_action_overdue(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = overdue_rules.action_overdue(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.action_overdue_table(report))
    return 0


register = common.report(
    "action-overdue",
    "which promised actions are past their day, and who owns them",
    handle_action_overdue,
    dates="as-of",
)
