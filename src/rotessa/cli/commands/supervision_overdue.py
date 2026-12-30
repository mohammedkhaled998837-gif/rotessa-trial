"""The handler for the carers past their next supervision."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_overdue as view_render
from rotessa.domain import supervision_overdue as overdue_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision overdue report."""
    parser = actions.add_parser(
        "supervision-overdue", help="which carers are past their next supervision, and by how long"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_supervision_overdue)


def handle_supervision_overdue(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = overdue_rules.supervision_overdue(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "last_held_on": row.last_held_on.isoformat(),
                "next_due_on": row.next_due_on.isoformat(),
                "overdue_days": row.overdue_days,
            }
            for row in report.rows
        ],
        view_render.supervision_overdue_csv(report)
        if args.csv
        else view_render.supervision_overdue_text(report),
    )
    return 0
