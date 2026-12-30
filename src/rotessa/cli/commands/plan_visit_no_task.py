"""The handler for the active plan lines with no task."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_visit_no_task as view_render
from rotessa.domain import plan_visit_no_task as task_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan visit no task report."""
    parser = actions.add_parser(
        "plan-visit-no-task", help="which active plan lines say nothing about what the visit is for"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_plan_visit_no_task)


def handle_plan_visit_no_task(ctx: CliContext, args: argparse.Namespace) -> int:
    report = task_rules.plan_visit_no_task(ctx.database)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "plan_version": row.plan_version,
                "weekday": row.weekday,
                "start_minute": row.start_minute,
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.plan_visit_no_task_csv(report)
        if args.csv
        else view_render.plan_visit_no_task_text(report),
    )
    return 0
