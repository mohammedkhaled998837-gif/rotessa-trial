"""The handler for what the care behind an overdue review is worth."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_review_value as view_render
from rotessa.domain import plan_review_value as review_rules


def handle_plan_review_value(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = review_rules.plan_review_value(ctx.database, as_of=as_of)
    common.emit_table(ctx, args, view_render.plan_review_value_table(report))
    return 0


register = common.report(
    "plan-review-value",
    "what the care behind an overdue plan review is worth",
    handle_plan_review_value,
    dates="as-of",
)
