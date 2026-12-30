"""The handler for the clients nobody has visited for a while."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_silence as view_render
from rotessa.domain import client_silence as silence_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the silent client report."""
    parser = actions.add_parser(
        "client-silence", help="active clients nobody has visited for a while"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    parser.add_argument("--days", type=int, default=silence_rules.DEFAULT_DAYS, metavar="DAYS")
    common.add_csv(parser)
    common.add_json(parser)
    parser.set_defaults(handler=handle_client_silence)


def handle_client_silence(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = silence_rules.client_silence(ctx.database, as_of=as_of, days=args.days)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "last_visit": None if row.last_visit_on is None else row.last_visit_on.isoformat(),
                "days_since": row.days_since,
            }
            for row in rows
        ],
        view_render.client_silence_csv(rows)
        if args.csv
        else view_render.client_silence_text(rows, days=args.days),
    )
    return 0
