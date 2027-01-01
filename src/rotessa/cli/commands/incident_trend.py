"""The handler for how many incidents happen a month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_trend as view_render
from rotessa.domain import incident_trend as trend_rules


def handle_incident_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = trend_rules.incident_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "low": row.low,
                "medium": row.medium,
                "high": row.high,
                "incidents": row.incidents,
                "high_bp": row.high_bp,
            }
            for row in rows
        ],
        view_render.incident_trend_csv(rows) if args.csv else view_render.incident_trend_text(rows),
    )
    return 0


register = common.report(
    "incident-trend",
    "how many incidents happen a month",
    handle_incident_trend,
    dates="window",
)
