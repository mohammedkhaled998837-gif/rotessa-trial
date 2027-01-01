"""The handler for the active plans with no lines."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_no_lines as view_render
from rotessa.domain import plan_no_lines as empty_plan_rules


def handle_plan_no_lines(ctx: CliContext, args: argparse.Namespace) -> int:
    report = empty_plan_rules.plan_no_lines(ctx.database)
    common.emit_table(ctx, args, view_render.plan_no_lines_table(report))
    return 0


register = common.report(
    "plan-no-lines",
    "which active plans generate no visits",
    handle_plan_no_lines,
)
