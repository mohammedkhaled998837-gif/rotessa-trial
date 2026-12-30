"""The handler for visits dated before the plan began."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_before_plan_start as view_render
from rotessa.domain import visit_before_plan_start as plan_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit before plan start report."""
    parser = common.add_window(
        actions,
        "visit-before-plan-start",
        "which visits are dated before the client's plan began",
        handle_visit_before_plan_start,
    )
    common.add_csv(parser)


def handle_visit_before_plan_start(ctx: CliContext, args: argparse.Namespace) -> int:
    report = plan_rules.visit_before_plan_start(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "visit_date": row.visit_date.isoformat(),
                "client_reference": row.client_reference,
                "plan_starts_on": row.plan_starts_on.isoformat(),
                "days_early": row.days_early,
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.visit_before_plan_start_csv(report)
        if args.csv
        else view_render.visit_before_plan_start_text(report),
    )
    return 0
