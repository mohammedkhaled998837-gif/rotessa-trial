"""The handler for what an hour of care costs to deliver."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import unit_cost as view_render
from rotessa.domain import unit_cost as unit_cost_rules


def handle_unit_cost(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        months = unit_cost_rules.unit_cost_by_month(ctx.database, start=args.start, end=args.end)
        ctx.emit(
            [
                {
                    "month": month.month_start.isoformat()[:7],
                    "cost_cents": month.cost_cents,
                    "delivered_minutes": month.delivered_minutes,
                    "cost_per_hour_cents": month.cost_per_hour_cents,
                }
                for month in months
            ],
            view_render.unit_cost_month_csv(months)
            if args.csv
            else view_render.unit_cost_month_text(months),
        )
        return 0
    figure = unit_cost_rules.unit_cost(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "cost_cents": figure.cost_cents,
            "delivered_minutes": figure.delivered_minutes,
            "cost_per_hour_cents": figure.cost_per_hour_cents,
        },
        view_render.unit_cost_csv(figure) if args.csv else view_render.unit_cost_text(figure),
    )
    return 0
