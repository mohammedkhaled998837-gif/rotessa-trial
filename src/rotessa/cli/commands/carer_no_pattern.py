"""The handler for the carers with no pattern on file."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_no_pattern as view_render
from rotessa.domain import carer_no_pattern as pattern_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer no pattern report."""
    parser = actions.add_parser(
        "carer-no-pattern", help="which active carers have recorded no day they cannot work"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_carer_no_pattern)


def handle_carer_no_pattern(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pattern_rules.carer_no_pattern(ctx.database)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "contracted_minutes_per_week": row.contracted_minutes_per_week,
                "skills": row.skills,
            }
            for row in report.rows
        ],
        view_render.carer_no_pattern_csv(report)
        if args.csv
        else view_render.carer_no_pattern_text(report),
    )
    return 0
