"""The handler for the doses nobody answered for."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_gaps as view_render
from rotessa.domain import medication_gaps as gap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication gaps report."""
    parser = actions.add_parser("medication-gaps", help="doses due that nobody answered for")
    parser.add_argument("--on", type=common.iso_date)
    parser.add_argument(
        "--as-of",
        dest="as_of_minute",
        type=common.clock_time,
        metavar="HH:MM",
        help="only doses due by this time of day",
    )
    common.add_csv(parser)
    common.add_json(parser)
    parser.set_defaults(handler=handle_medication_gaps)


def handle_medication_gaps(ctx: CliContext, args: argparse.Namespace) -> int:
    on = args.on or ctx.clock.today()
    rows = gap_rules.medication_gaps(ctx.database, on=on, as_of_minute=args.as_of_minute)
    ctx.emit(
        [
            {"due_at": row.due_at, "client": row.client_reference, "medicine": row.medication}
            for row in rows
        ],
        view_render.medication_gaps_csv(rows)
        if args.csv
        else view_render.medication_gaps_text(rows, on.isoformat()),
    )
    return 0
