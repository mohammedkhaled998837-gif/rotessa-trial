"""The handler for the carers holding no skill."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_no_skill as view_render
from rotessa.domain import carer_no_skill as skill_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer no skill report."""
    parser = actions.add_parser("carer-no-skill", help="which active carers hold no skill")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_carer_no_skill)


def handle_carer_no_skill(ctx: CliContext, args: argparse.Namespace) -> int:
    report = skill_rules.carer_no_skill(ctx.database)
    ctx.emit(
        [
            {"carer_reference": row.carer_reference, "carer_name": row.carer_name}
            for row in report.rows
        ],
        view_render.carer_no_skill_csv(report)
        if args.csv
        else view_render.carer_no_skill_text(report),
    )
    return 0
