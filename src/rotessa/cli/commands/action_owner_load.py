"""The handler for who is carrying the open incident actions."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import action_owner_load as view_render
from rotessa.domain import action_owner_load as load_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the action owner load report."""
    parser = actions.add_parser(
        "action-owner-load", help="who is carrying the open incident actions, and how late"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_action_owner_load)


def handle_action_owner_load(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = load_rules.action_owner_load(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "owner": row.owner,
                "open_actions": row.open_actions,
                "overdue": row.overdue,
                "oldest_days_late": row.oldest_days_late,
            }
            for row in report.rows
        ],
        view_render.action_owner_load_csv(report)
        if args.csv
        else view_render.action_owner_load_text(report),
    )
    return 0
