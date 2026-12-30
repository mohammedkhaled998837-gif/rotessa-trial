"""The handler for what each carer is still owed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_owed as view_render
from rotessa.domain import pay_owed as owed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay owed report."""
    parser = actions.add_parser(
        "pay-owed", help="what each carer is still owed, and how long the oldest has waited"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_pay_owed)


def handle_pay_owed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = owed_rules.pay_owed(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "periods": row.periods,
                "minutes": row.minutes,
                "owed_cents": row.owed_cents,
                "oldest_period_end": row.oldest_period_end.isoformat(),
                "waiting_days": row.waiting_days,
            }
            for row in report.rows
        ],
        view_render.pay_owed_csv(report) if args.csv else view_render.pay_owed_text(report),
    )
    return 0
