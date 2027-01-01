"""The handler for whether each client gets the visits their plan asks for."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_frequency as view_render
from rotessa.domain import visit_frequency as frequency_rules


def handle_visit_frequency(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = frequency_rules.visit_frequency(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "planned_visits": row.planned_visits,
                "delivered_visits": row.delivered_visits,
                "delivered_bp": row.delivered_bp,
            }
            for row in rows
        ],
        view_render.visit_frequency_csv(rows)
        if args.csv
        else view_render.visit_frequency_text(rows),
    )
    return 0


register = common.report(
    "visit-frequency",
    "whether each client gets the visits the plan asks for",
    handle_visit_frequency,
    dates="window",
)
