"""The handler for the plans reviewed before they start."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_review_before_start as view_render
from rotessa.domain import plan_review_before_start as review_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan review before start report."""
    parser = actions.add_parser(
        "plan-review-before-start",
        help="which plans come due for review before they start",
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_plan_review_before_start)


def handle_plan_review_before_start(ctx: CliContext, args: argparse.Namespace) -> int:
    report = review_rules.plan_review_before_start(ctx.database)
    ctx.emit(
        [
            {
                "plan_id": row.plan_id,
                "client_reference": row.client_reference,
                "version": row.version,
                "starts_on": row.starts_on.isoformat(),
                "review_due_on": row.review_due_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.plan_review_before_start_csv(report)
        if args.csv
        else view_render.plan_review_before_start_text(report),
    )
    return 0
