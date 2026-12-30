"""The handler for what an hour of care leaves after the pay."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import margin_per_hour as view_render
from rotessa.domain import margin_per_hour as hour_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the margin per hour report."""
    parser = common.add_window(
        actions,
        "margin-per-hour",
        "what an hour of care leaves after the pay",
        handle_margin_per_hour,
    )
    common.add_csv(parser)


def handle_margin_per_hour(ctx: CliContext, args: argparse.Namespace) -> int:
    report = hour_rules.margin_per_hour(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "revenue_cents": month.revenue_cents,
                "cost_cents": month.cost_cents,
                "margin_cents": month.margin_cents,
                "delivered_minutes": month.delivered_minutes,
                "margin_per_hour_cents": month.margin_per_hour_cents,
            }
            for month in report.months
        ],
        view_render.margin_per_hour_csv(report)
        if args.csv
        else view_render.margin_per_hour_text(report),
    )
    return 0
