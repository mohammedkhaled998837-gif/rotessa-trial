"""The handler for how long incidents stay open."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_response as view_render
from rotessa.domain import incident_response as response_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident response report."""
    parser = common.add_window(
        actions, "incident-response", "how long incidents stay open", handle_incident_response
    )
    common.add_csv(parser)


def handle_incident_response(ctx: CliContext, args: argparse.Namespace) -> int:
    trend = response_rules.incident_response(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "incidents": month.incidents,
                "closed": month.closed,
                "open": month.open,
                "average_days": month.average_days,
            }
            for month in trend.months
        ],
        view_render.incident_response_csv(trend)
        if args.csv
        else view_render.incident_response_text(trend),
    )
    return 0
