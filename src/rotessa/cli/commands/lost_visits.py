"""The handler for the care that did not happen and what it was worth."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import lost_visits as view_render
from rotessa.domain import lost_visits as loss_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the lost visits report."""
    parser = common.add_window(
        actions,
        "lost-visits",
        "missed and cancelled care, and what the missed part was worth",
        handle_lost_visits,
    )
    common.add_csv(parser)


def handle_lost_visits(ctx: CliContext, args: argparse.Namespace) -> int:
    report = loss_rules.lost_visits(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "missed_visits": row.missed_visits,
                "missed_minutes": row.missed_minutes,
                "cancelled_visits": row.cancelled_visits,
                "cancelled_minutes": row.cancelled_minutes,
                "value_cents": row.value_cents,
            }
            for row in report.clients
        ],
        view_render.lost_visits_csv(report.clients)
        if args.csv
        else view_render.lost_visits_text(report),
    )
    return 0
