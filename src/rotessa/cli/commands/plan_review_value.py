"""The handler for what the care behind an overdue review is worth."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_review_value as view_render
from rotessa.domain import plan_review_value as review_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the plan review value report."""
    parser = actions.add_parser(
        "plan-review-value", help="what the care behind an overdue plan review is worth"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_plan_review_value)


def handle_plan_review_value(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = review_rules.plan_review_value(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "version": row.version,
                "review_due_on": row.review_due_on.isoformat(),
                "days_late": row.days_late,
                "weekly_minutes": row.weekly_minutes,
                "weekly_value_cents": row.weekly_value_cents,
            }
            for row in report.rows
        ],
        view_render.plan_review_value_csv(report)
        if args.csv
        else view_render.plan_review_value_text(report),
    )
    return 0
