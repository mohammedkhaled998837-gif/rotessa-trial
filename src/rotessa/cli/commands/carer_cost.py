"""The handler for what each carer costs an hour of delivered care."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_cost as view_render
from rotessa.domain import carer_cost as cost_rules


def handle_carer_cost(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = cost_rules.carer_cost(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "cost_cents": row.cost_cents,
                "visits": row.visits,
                "delivered_minutes": row.delivered_minutes,
                "cost_per_hour_cents": row.cost_per_hour_cents,
            }
            for row in rows
        ],
        view_render.carer_cost_csv(rows) if args.csv else view_render.carer_cost_text(rows),
    )
    return 0
