"""The handler for the skills the plans ask for against the carers who hold them."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import skill_gap as view_render
from rotessa.domain import skill_gap as gap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register this report, which reads the state of things rather than a window."""
    parser = actions.add_parser(
        "skill-gap", help="the skills the plans ask for against the carers who hold them"
    )
    parser.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(parser)
    parser.set_defaults(handler=handle_skill_gap)


def handle_skill_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.skill_gap(ctx.database)
    ctx.emit(
        {
            "uncovered": [gap.skill for gap in report.uncovered],
            "skills": [
                {
                    "skill": gap.skill,
                    "plan_lines": gap.plan_lines,
                    "carers": gap.carers,
                    "lines_per_carer": gap.lines_per_carer,
                }
                for gap in report.skills
            ],
        },
        view_render.skill_gap_csv(report) if args.csv else view_render.skill_gap_text(report),
    )
    return 0
