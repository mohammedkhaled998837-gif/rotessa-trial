"""The handler for what each client's plan asks for against what arrived."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import client_delivery as view_render
from rotessa.domain import client_delivery as delivery_rules


def handle_client_delivery(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = delivery_rules.client_delivery(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "planned_minutes": row.planned_minutes,
                "delivered_minutes": row.delivered_minutes,
                "missing_minutes": row.missing_minutes,
                "delivery_bp": row.delivery_bp,
            }
            for row in rows
        ],
        view_render.client_delivery_csv(rows)
        if args.csv
        else view_render.client_delivery_text(rows),
    )
    return 0
