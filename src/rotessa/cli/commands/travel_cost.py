"""The handler for the paid time between visits."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import travel_cost as view_render
from rotessa.domain import travel_cost as travel_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the travel cost report."""
    parser = common.add_window(
        actions, "travel-cost", "the paid time between one visit and the next", handle_travel_cost
    )
    common.add_csv(parser)


def handle_travel_cost(ctx: CliContext, args: argparse.Namespace) -> int:
    report = travel_rules.travel_cost(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "days": row.days,
                "visits": row.visits,
                "gap_minutes": row.gap_minutes,
                "gap_a_day_minutes": row.gap_a_day_minutes,
                "cost_cents": row.cost_cents,
            }
            for row in report.carers
        ],
        view_render.travel_cost_csv(report) if args.csv else view_render.travel_cost_text(report),
    )
    return 0
