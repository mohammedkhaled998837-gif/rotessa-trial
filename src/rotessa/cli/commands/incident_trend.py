"""The handler for how many incidents happen a month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_trend as view_render
from rotessa.domain import incident_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident trend report."""
    parser = common.add_window(
        actions, "incident-trend", "how many incidents happen a month", handle_incident_trend
    )
    common.add_csv(parser)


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
