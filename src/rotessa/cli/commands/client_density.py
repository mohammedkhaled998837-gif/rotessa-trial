"""The handler for where the clients are."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_density as view_render
from rotessa.domain import client_density as density_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register this report, which reads the state of things rather than a window."""
    parser = actions.add_parser("client-density", help="where the clients are, by postcode")
    parser.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(parser)
    parser.set_defaults(handler=handle_client_density)


def handle_client_density(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = density_rules.client_density(ctx.database)
    ctx.emit(
        [
            {
                "area": row.area,
                "clients": row.clients,
                "planned_minutes_per_week": row.planned_minutes_per_week,
                "minutes_per_client": row.minutes_per_client,
            }
            for row in rows
        ],
        view_render.client_density_csv(rows) if args.csv else view_render.client_density_text(rows),
    )
    return 0
