"""The handler for how long each client's care was suspended."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_pauses as view_render
from rotessa.domain import client_pauses as pause_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client pauses report."""
    parser = common.add_window(
        actions,
        "client-pauses",
        "how long each client's care was suspended, and the visits it cancelled",
        handle_client_pauses,
    )
    common.add_csv(parser)


def handle_client_pauses(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pause_rules.client_pauses(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "pauses": row.pauses,
                "days": row.days,
                "longest_days": row.longest_days,
                "cancelled_visits": row.cancelled_visits,
                "cancelled_minutes": row.cancelled_minutes,
            }
            for row in report.rows
        ],
        view_render.client_pauses_csv(report)
        if args.csv
        else view_render.client_pauses_text(report),
    )
    return 0
