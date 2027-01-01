"""The handler for who is carrying the open incident actions."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import action_owner_load as view_render
from rotessa.domain import action_owner_load as load_rules


def handle_action_owner_load(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = load_rules.action_owner_load(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.action_owner_load_table(report))
    return 0


register = common.report(
    "action-owner-load",
    "who is carrying the open incident actions, and how late",
    handle_action_owner_load,
    dates="as-of",
)
