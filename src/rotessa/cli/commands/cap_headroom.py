"""The handler for how much of each contract's funded week is unbooked."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import cap_headroom as view_render
from rotessa.domain import cap_headroom as headroom_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the funded week headroom report."""
    parser = actions.add_parser(
        "cap-headroom", help="how much of each contract's funded week is still unbooked"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_cap_headroom)


def handle_cap_headroom(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = headroom_rules.cap_headroom(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "funder_name": row.funder_name,
                "clients": row.clients,
                "funded_minutes_per_week": row.funded_minutes_per_week,
                "planned_minutes_per_week": row.planned_minutes_per_week,
                "headroom_minutes": row.headroom_minutes,
                "headroom_cents": row.headroom_cents,
            }
            for row in report.rows
        ],
        view_render.cap_headroom_csv(report) if args.csv else view_render.cap_headroom_text(report),
    )
    return 0
