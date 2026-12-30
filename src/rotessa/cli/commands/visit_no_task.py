"""The handler for the visits with no task."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_no_task as view_render
from rotessa.domain import visit_no_task as task_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit no task report."""
    parser = common.add_window(
        actions,
        "visit-no-task",
        "which rostered visits say nothing about what the carer is there to do",
        handle_visit_no_task,
    )
    common.add_csv(parser)


def handle_visit_no_task(ctx: CliContext, args: argparse.Namespace) -> int:
    report = task_rules.visit_no_task(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "state": row.state,
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.visit_no_task_csv(report)
        if args.csv
        else view_render.visit_no_task_text(report),
    )
    return 0
