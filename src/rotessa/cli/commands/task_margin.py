"""The handler for what each kind of care earns over its pay."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import task_margin as view_render
from rotessa.domain import task_margin as margin_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the task margin report."""
    parser = common.add_window(
        actions, "task-margin", "what each kind of care earns over its pay", handle_task_margin
    )
    common.add_csv(parser)


def handle_task_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    report = margin_rules.task_margins(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "task": row.task,
                "delivered_minutes": row.delivered_minutes,
                "billed_cents": row.billed_cents,
                "pay_cents": row.pay_cents,
                "margin_cents": row.margin_cents,
                "margin_per_hour_cents": row.margin_per_hour_cents,
            }
            for row in report.rows
        ],
        view_render.task_margin_csv(report) if args.csv else view_render.task_margin_text(report),
    )
    return 0
