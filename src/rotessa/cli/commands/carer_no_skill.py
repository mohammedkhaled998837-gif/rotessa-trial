"""The handler for the carers holding no skill."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_no_skill as view_render
from rotessa.domain import carer_no_skill as skill_rules


def handle_carer_no_skill(ctx: CliContext, args: argparse.Namespace) -> int:
    report = skill_rules.carer_no_skill(ctx.database)
    common.emit_table(ctx, args, view_render.carer_no_skill_table(report))
    return 0


register = common.report(
    "carer-no-skill",
    "which active carers hold no skill",
    handle_carer_no_skill,
)
