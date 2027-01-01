"""The handler for what each client's plan is worth a week."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_plan_value as view_render
from rotessa.domain import client_plan_value as value_rules


def handle_client_plan_value(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = value_rules.client_plan_value(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.client_plan_value_table(report))
    return 0


register = common.report(
    "client-plan-value",
    "what each client's plan is worth a week",
    handle_client_plan_value,
    dates="as-of",
)
