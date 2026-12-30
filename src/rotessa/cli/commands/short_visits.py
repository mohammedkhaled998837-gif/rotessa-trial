"""The handler for the visits that stopped early."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import short_visits as view_render
from rotessa.domain import short_visits as short_rules


def handle_short_visits(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = short_rules.short_visits(ctx.database, start=args.start, end=args.end)
    if args.by_carer:
        carers = short_rules.by_carer(rows)
        ctx.emit(
            [
                {
                    "carer": row.carer_reference,
                    "visits": row.visits,
                    "shortfall_minutes": row.shortfall_minutes,
                }
                for row in carers
            ],
            view_render.by_carer_csv(carers) if args.csv else view_render.by_carer_text(carers),
        )
        return 0
    summary = short_rules.summarise(rows)
    ctx.emit(
        {
            "visits": summary.visits,
            "shortfall_minutes": summary.shortfall_minutes,
            "shortfall_bp": summary.shortfall_bp,
            "short": [
                {
                    "client": row.client_reference,
                    "carer": row.carer_reference,
                    "date": row.visit_date.isoformat(),
                    "booked_minutes": row.booked_minutes,
                    "delivered_minutes": row.delivered,
                    "shortfall_minutes": row.shortfall,
                    "reason": row.reason,
                }
                for row in rows
            ],
        },
        view_render.short_visits_csv(rows)
        if args.csv
        else view_render.short_visits_text(rows, summary),
    )
    return 0
