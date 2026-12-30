"""The handler for how many carers hold each course."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_by_course as view_render
from rotessa.domain import training_by_course as coverage_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the courses report, which reads the state of things on a day."""
    courses = actions.add_parser(
        "training-by-course", help="how many carers hold each mandatory course"
    )
    courses.add_argument("--as-of", type=common.iso_date)
    courses.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(courses)
    courses.set_defaults(handler=handle_training_by_course)


def handle_training_by_course(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = coverage_rules.training_by_course(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "course": row.course,
                "current": row.current,
                "expiring": row.expiring,
                "expired": row.expired,
                "missing": row.missing,
                "covered_bp": row.covered_bp,
            }
            for row in rows
        ],
        view_render.training_by_course_csv(rows)
        if args.csv
        else view_render.training_by_course_text(rows),
    )
    return 0
