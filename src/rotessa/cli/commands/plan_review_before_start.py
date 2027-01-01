"""The handler for the plans reviewed before they start."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_review_before_start as view_render
from rotessa.domain import plan_review_before_start as review_rules


def handle_plan_review_before_start(ctx: CliContext, args: argparse.Namespace) -> int:
    report = review_rules.plan_review_before_start(ctx.database)
    common.emit_table(ctx, args, view_render.plan_review_before_start_table(report))
    return 0


register = common.report(
    "plan-review-before-start",
    "which plans come due for review before they start",
    handle_plan_review_before_start,
)
