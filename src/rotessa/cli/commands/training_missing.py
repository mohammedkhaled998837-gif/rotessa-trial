"""The handler for the carers with no record of a course."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_missing as view_render
from rotessa.domain import training_missing as missing_rules
from rotessa.specs.enums import TrainingCourse


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training missing report."""
    parser = actions.add_parser(
        "training-missing", help="which active carers have no record of a course"
    )
    parser.add_argument("--course", type=common.enum_type(TrainingCourse, "course"), required=True)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_training_missing)


def handle_training_missing(ctx: CliContext, args: argparse.Namespace) -> int:
    report = missing_rules.training_missing(ctx.database, course=args.course)
    ctx.emit(
        [{"carer_reference": row.carer_reference} for row in report.rows],
        view_render.training_missing_csv(report)
        if args.csv
        else view_render.training_missing_text(report),
    )
    return 0
