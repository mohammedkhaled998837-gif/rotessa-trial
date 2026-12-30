"""The handler for what each client's care consisted of."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_tasks as view_render
from rotessa.domain import client_tasks as task_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client tasks report."""
    parser = common.add_window(
        actions, "client-tasks", "what each client's care consisted of", handle_client_tasks
    )
    common.add_csv(parser)


def handle_client_tasks(ctx: CliContext, args: argparse.Namespace) -> int:
    report = task_rules.client_tasks(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "task": row.task,
                "visits": row.visits,
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.client_tasks_csv(report) if args.csv else view_render.client_tasks_text(report),
    )
    return 0
