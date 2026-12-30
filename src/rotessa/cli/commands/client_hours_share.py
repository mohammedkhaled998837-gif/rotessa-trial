"""The handler for how much of the rota one client carries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_hours_share as view_render
from rotessa.domain import client_hours_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client hours share report."""
    parser = common.add_window(
        actions, "client-hours-share", "how much of the rota one client carries", handle_hours
    )
    common.add_csv(parser)


def handle_hours(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.client_hours_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "visits": row.visits,
                "minutes": row.minutes,
                "share_bp": report.share_bp(row),
            }
            for row in report.clients
        ],
        view_render.client_hours_share_csv(report)
        if args.csv
        else view_render.client_hours_share_text(report),
    )
    return 0
