"""The handler for what the planned care is worth by kind."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_task_value as view_render
from rotessa.domain import plan_task_value as value_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan task value report."""
    parser = actions.add_parser(
        "plan-task-value", help="what the planned care is worth a week, by kind of care"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_plan_task_value)


def handle_plan_task_value(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = value_rules.plan_task_value(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "task": row.task,
                "clients": row.clients,
                "weekly_minutes": row.weekly_minutes,
                "weekly_value_cents": row.weekly_value_cents,
                "value_per_hour_cents": row.value_per_hour_cents,
            }
            for row in report.rows
        ],
        view_render.plan_task_value_csv(report)
        if args.csv
        else view_render.plan_task_value_text(report),
    )
    return 0
