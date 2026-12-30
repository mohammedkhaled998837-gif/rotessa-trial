"""The handler for how many carers a client's care arrives with."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_continuity as view_render
from rotessa.domain import client_continuity as continuity_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client continuity report."""
    parser = common.add_window(
        actions,
        "client-continuity",
        "how many carers each client's delivered care came from",
        handle_client_continuity,
    )
    common.add_csv(parser)


def handle_client_continuity(ctx: CliContext, args: argparse.Namespace) -> int:
    report = continuity_rules.client_continuity(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "visits": row.visits,
                "carers": row.carers,
                "top_carer_reference": row.top_carer_reference,
                "top_carer_visits": row.top_carer_visits,
                "top_share_bp": row.top_share_bp,
                "new_carers": row.new_carers,
            }
            for row in report.rows
        ],
        view_render.client_continuity_csv(report)
        if args.csv
        else view_render.client_continuity_text(report),
    )
    return 0
