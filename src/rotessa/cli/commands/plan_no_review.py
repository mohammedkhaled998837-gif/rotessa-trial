"""The handler for the active plans with no review date."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_no_review as view_render
from rotessa.domain import plan_no_review as review_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan no review report."""
    parser = actions.add_parser("plan-no-review", help="which active plans have no review date")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_plan_no_review)


def handle_plan_no_review(ctx: CliContext, args: argparse.Namespace) -> int:
    report = review_rules.plan_no_review(ctx.database)
    ctx.emit(
        [
            {
                "plan_id": row.plan_id,
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "starts_on": row.starts_on.isoformat(),
                "version": row.version,
            }
            for row in report.rows
        ],
        view_render.plan_no_review_csv(report)
        if args.csv
        else view_render.plan_no_review_text(report),
    )
    return 0
