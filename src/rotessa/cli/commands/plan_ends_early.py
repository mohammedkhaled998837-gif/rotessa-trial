"""The handler for care plans that end before they start."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_ends_early as view_render
from rotessa.domain import plan_ends_early as plan_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan ends early report."""
    parser = common.add_window(
        actions,
        "plan-ends-early",
        "which care plans end before they start",
        handle_plan_ends_early,
    )
    common.add_csv(parser)


def handle_plan_ends_early(ctx: CliContext, args: argparse.Namespace) -> int:
    report = plan_rules.plan_ends_early(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "plan_id": row.plan_id,
                "client_reference": row.client_reference,
                "version": row.version,
                "starts_on": row.starts_on.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "days_short": row.days_short,
            }
            for row in report.rows
        ],
        view_render.plan_ends_early_csv(report)
        if args.csv
        else view_render.plan_ends_early_text(report),
    )
    return 0
