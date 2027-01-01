"""The handler for what each kind of care cost in pay."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import task_cost as view_render
from rotessa.domain import task_cost as cost_rules


def handle_task_cost(ctx: CliContext, args: argparse.Namespace) -> int:
    report = cost_rules.task_costs(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "task": row.task,
                "visits": row.visits,
                "delivered_minutes": row.delivered_minutes,
                "pay_cents": row.pay_cents,
                "cost_per_hour_cents": row.cost_per_hour_cents,
            }
            for row in report.rows
        ],
        view_render.task_cost_csv(report) if args.csv else view_render.task_cost_text(report),
    )
    return 0


register = common.report(
    "task-cost",
    "what each kind of care cost in pay",
    handle_task_cost,
    dates="window",
)
