"""The handler for how late care plan reviews happen."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import review_lag as view_render
from rotessa.domain import review_lag as lag_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the review lag report."""
    parser = common.add_window(
        actions, "review-lag", "how late care plan reviews actually happen", handle_review_lag
    )
    common.add_csv(parser)


def handle_review_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lag_rules.review_lag(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "review_due": row.review_due_on.isoformat(),
                "reviewed_on": row.reviewed_on.isoformat(),
                "days_late": row.days_late,
            }
            for row in report.reviews
        ],
        view_render.review_lag_csv(report) if args.csv else view_render.review_lag_text(report),
    )
    return 0
