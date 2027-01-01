"""The handler for the pay periods nobody has paid."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_run_owed as view_render
from rotessa.domain import pay_run_owed as owed_rules


def handle_pay_run_owed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = owed_rules.pay_run_owed(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.pay_run_owed_table(report))
    return 0


register = common.report(
    "pay-run-owed",
    "which pay periods are unpaid, and how long each has been waiting",
    handle_pay_run_owed,
    dates="as-of",
)
