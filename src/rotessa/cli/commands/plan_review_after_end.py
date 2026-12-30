"""The handler for plans reviewed after they end."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_review_after_end as view_render
from rotessa.domain import plan_review_after_end as review_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan review after end report."""
    parser = common.add_window(
        actions,
        "plan-review-after-end",
        "which plans are reviewed after they have already ended",
        handle_plan_review_after_end,
    )
    common.add_csv(parser)


def handle_plan_review_after_end(ctx: CliContext, args: argparse.Namespace) -> int:
    report = review_rules.plan_review_after_end(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "plan_id": row.plan_id,
                "client_reference": row.client_reference,
                "version": row.version,
                "ends_on": row.ends_on.isoformat(),
                "review_due_on": row.review_due_on.isoformat(),
                "days_late": row.days_late,
            }
            for row in report.rows
        ],
        view_render.plan_review_after_end_csv(report)
        if args.csv
        else view_render.plan_review_after_end_text(report),
    )
    return 0
