"""The handler for what the agency gave back, month by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credit_trend as view_render
from rotessa.domain import credit_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credit trend report."""
    parser = common.add_window(
        actions, "credit-trend", "what the agency gave back, month by month", handle_credit_trend
    )
    common.add_csv(parser)


def handle_credit_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = trend_rules.credit_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "notes": month.notes,
                "credited_cents": month.credited_cents,
                "billed_cents": month.billed_cents,
                "share_bp": month.share_bp,
            }
            for month in trend.months
        ],
        view_render.credit_trend_csv(trend) if args.csv else view_render.credit_trend_text(trend),
    )
    return 0
