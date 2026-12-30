"""The handler for what an hour of delivered care cost in pay."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_per_delivered_hour as view_render
from rotessa.domain import pay_per_delivered_hour as hour_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay per delivered hour report."""
    parser = common.add_window(
        actions, "pay-per-delivered-hour", "what an hour of delivered care cost in pay", handle_hour
    )
    common.add_csv(parser)


def handle_hour(ctx: CliContext, args: argparse.Namespace) -> int:
    report = hour_rules.pay_per_delivered_hour(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "pay_cents": month.pay_cents,
                "delivered_minutes": month.delivered_minutes,
                "cost_per_hour_cents": month.cost_per_hour_cents,
            }
            for month in report.months
        ],
        view_render.pay_per_delivered_hour_csv(report)
        if args.csv
        else view_render.pay_per_delivered_hour_text(report),
    )
    return 0
