"""The handler for care that ends in the window."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_endings as view_render
from rotessa.domain import plan_endings as ending_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan endings report."""
    parser = common.add_window(
        actions,
        "plan-endings",
        "the care that ends in the window, and the billing it takes with it",
        handle_plan_endings,
    )
    common.add_csv(parser)


def handle_plan_endings(ctx: CliContext, args: argparse.Namespace) -> int:
    report = ending_rules.plan_endings(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "version": row.version,
                "ends_on": row.ends_on.isoformat(),
                "weekly_minutes": row.weekly_minutes,
                "weekly_value_cents": row.weekly_value_cents,
            }
            for row in report.rows
        ],
        view_render.plan_endings_csv(report) if args.csv else view_render.plan_endings_text(report),
    )
    return 0
