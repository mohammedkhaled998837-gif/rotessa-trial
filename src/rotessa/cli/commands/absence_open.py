"""The handler for the carers who are away now."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_open as view_render
from rotessa.domain import absence_open as open_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence open report."""
    parser = actions.add_parser(
        "absence-open", help="which carers are away now, and for how long they have been away"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_absence_open)


def handle_absence_open(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = open_rules.absence_open(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "starts_on": row.starts_on.isoformat(),
                "days_away": row.days_away,
                "return_to_work_on": (
                    None if row.return_to_work_on is None else row.return_to_work_on.isoformat()
                ),
            }
            for row in report.rows
        ],
        view_render.absence_open_csv(report) if args.csv else view_render.absence_open_text(report),
    )
    return 0
