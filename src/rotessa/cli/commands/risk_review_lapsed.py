"""The handler for the client risk reviews past due."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import risk_review_lapsed as view_render
from rotessa.domain import risk_review_lapsed as lapsed_rules


def handle_risk_review_lapsed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = lapsed_rules.risk_review_lapsed(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.risk_review_lapsed_table(report))
    return 0


register = common.report(
    "risk-review-lapsed",
    "which client risk reviews are past their date, and by how long",
    handle_risk_review_lapsed,
    dates="as-of",
)
