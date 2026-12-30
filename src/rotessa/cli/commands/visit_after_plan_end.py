"""The handler for the visits dated after the plan ended."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_after_plan_end as view_render
from rotessa.domain import visit_after_plan_end as plan_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit after plan end report."""
    parser = common.add_window(
        actions,
        "visit-after-plan-end",
        "which visits are dated after the client's plan ended",
        handle_visit_after_plan_end,
    )
    common.add_csv(parser)


def handle_visit_after_plan_end(ctx: CliContext, args: argparse.Namespace) -> int:
    report = plan_rules.visit_after_plan_end(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "plan_version": row.plan_version,
                "plan_ends_on": row.plan_ends_on.isoformat(),
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.visit_after_plan_end_csv(report)
        if args.csv
        else view_render.visit_after_plan_end_text(report),
    )
    return 0
