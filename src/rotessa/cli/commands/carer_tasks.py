"""The handler for what kind of care each carer delivers."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_tasks as view_render
from rotessa.domain import carer_tasks as task_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer tasks report."""
    parser = common.add_window(
        actions, "carer-tasks", "what kind of care each carer delivers", handle_carer_tasks
    )
    common.add_csv(parser)


def handle_carer_tasks(ctx: CliContext, args: argparse.Namespace) -> int:
    report = task_rules.carer_tasks(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "task": row.task,
                "visits": row.visits,
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.carer_tasks_csv(report) if args.csv else view_render.carer_tasks_text(report),
    )
    return 0
