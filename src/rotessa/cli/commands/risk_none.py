"""The handler for the clients with no risk assessment at all."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import risk_none as view_render
from rotessa.domain import risk_none as none_rules


def handle_risk_none(ctx: CliContext, args: argparse.Namespace) -> int:
    report = none_rules.risk_none(ctx.database)
    common.emit_table(ctx, args, view_render.risk_none_table(report))
    return 0


register = common.report(
    "risk-none",
    "which clients have no risk assessment on record at all",
    handle_risk_none,
)
