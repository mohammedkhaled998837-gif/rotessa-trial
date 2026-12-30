"""The handler for the promised incident actions past their day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import action_overdue as view_render
from rotessa.domain import action_overdue as overdue_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the action overdue report."""
    parser = actions.add_parser(
        "action-overdue", help="which promised actions are past their day, and who owns them"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_action_overdue)


def handle_action_overdue(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = overdue_rules.action_overdue(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "action_id": row.action_id,
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "owner": row.owner,
                "due_on": row.due_on.isoformat(),
                "overdue_days": row.overdue_days,
            }
            for row in report.rows
        ],
        view_render.action_overdue_csv(report)
        if args.csv
        else view_render.action_overdue_text(report),
    )
    return 0
