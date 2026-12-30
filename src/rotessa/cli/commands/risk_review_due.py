"""The handler for which risk reviews come up by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import risk_review_due as view_render
from rotessa.domain import risk_review_due as review_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the risk review due report."""
    parser = common.add_window(
        actions,
        "risk-review-due",
        "which client risk reviews come up in each month, and how serious the risks are",
        handle_risk_review_due,
    )
    common.add_csv(parser)


def handle_risk_review_due(ctx: CliContext, args: argparse.Namespace) -> int:
    report = review_rules.risk_review_due(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "reviews": month.reviews,
                "high": month.high,
                "medium": month.medium,
                "low": month.low,
                "clients": month.clients,
                "high_share": month.high_share,
            }
            for month in report.months
        ],
        view_render.risk_review_due_csv(report)
        if args.csv
        else view_render.risk_review_due_text(report),
    )
    return 0
