"""The handler for how the client base splits across contracts."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_mix as view_render
from rotessa.domain import client_mix as mix_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the contract mix report."""
    parser = actions.add_parser("client-mix", help="how the client base splits across contracts")
    common.add_csv(parser)
    common.add_json(parser)
    parser.set_defaults(handler=handle_client_mix)


def handle_client_mix(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = mix_rules.client_mix(ctx.database)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "clients": row.clients,
                "planned_minutes_per_week": row.planned_minutes_per_week,
                "minutes_per_client": row.minutes_per_client,
            }
            for row in rows
        ],
        view_render.client_mix_csv(rows) if args.csv else view_render.client_mix_text(rows),
    )
    return 0
