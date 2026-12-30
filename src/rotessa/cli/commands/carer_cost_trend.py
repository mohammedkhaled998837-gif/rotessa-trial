"""The handler for what an hour of each carer's work cost by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_cost_trend as view_render
from rotessa.domain import carer_cost_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer cost trend report."""
    parser = common.add_window(
        actions,
        "carer-cost-trend",
        "what an hour of each carer's work cost in pay, month by month",
        handle_carer_cost_trend,
    )
    common.add_csv(parser)


def handle_carer_cost_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    report = trend_rules.carer_cost_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "month": row.month_start.isoformat()[:7],
                "delivered_minutes": row.delivered_minutes,
                "pay_cents": row.pay_cents,
                "cost_per_hour_cents": row.cost_per_hour_cents,
            }
            for row in report.rows
        ],
        view_render.carer_cost_trend_csv(report)
        if args.csv
        else view_render.carer_cost_trend_text(report),
    )
    return 0
