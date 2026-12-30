"""The handler for the pay behind each client's care."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_cost as view_render
from rotessa.domain import client_cost as cost_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the client cost report."""
    parser = common.add_window(
        actions, "client-cost", "what each client's care costs in pay", handle_client_cost
    )
    common.add_csv(parser)


def handle_client_cost(ctx: CliContext, args: argparse.Namespace) -> int:
    report = cost_rules.client_cost(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "minutes": row.minutes,
                "cost_cents": row.cost_cents,
                "cost_per_hour_cents": row.cost_per_hour_cents,
            }
            for row in report.clients
        ],
        view_render.client_cost_csv(report) if args.csv else view_render.client_cost_text(report),
    )
    return 0
