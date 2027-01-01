"""The handler for what each carer is still owed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_owed as view_render
from rotessa.domain import pay_owed as owed_rules


def handle_pay_owed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = owed_rules.pay_owed(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.pay_owed_table(report))
    return 0


register = common.report(
    "pay-owed",
    "what each carer is still owed, and how long the oldest has waited",
    handle_pay_owed,
    dates="as-of",
)
