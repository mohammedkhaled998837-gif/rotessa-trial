"""The handler for how wide the pay rates run inside each kind of contract."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_spread as view_render
from rotessa.domain import pay_spread as spread_rules


def handle_pay_spread(ctx: CliContext, args: argparse.Namespace) -> int:
    report = spread_rules.pay_spread(ctx.database)
    common.emit_table(ctx, args, view_render.pay_spread_table(report))
    return 0


register = common.report(
    "pay-spread",
    "how wide the pay rates run inside each kind of contract",
    handle_pay_spread,
)
