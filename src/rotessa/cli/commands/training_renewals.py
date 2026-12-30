"""The handler for the certificates that fall due soon."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_renewals as view_render
from rotessa.domain import training_renewals as renewal_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the renewals report."""
    parser = actions.add_parser(
        "training-renewals", help="certificates falling due in the next few weeks"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    parser.add_argument("--days", type=int, default=renewal_rules.DEFAULT_DAYS, metavar="DAYS")
    common.add_csv(parser)
    common.add_json(parser)
    parser.set_defaults(handler=handle_training_renewals)


def handle_training_renewals(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = renewal_rules.training_renewals(ctx.database, as_of=as_of, days=args.days)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "course": row.course,
                "expires_on": row.expires_on.isoformat(),
                "days_left": row.days_left,
            }
            for row in rows
        ],
        view_render.training_renewals_csv(rows)
        if args.csv
        else view_render.training_renewals_text(rows, args.days),
    )
    return 0
