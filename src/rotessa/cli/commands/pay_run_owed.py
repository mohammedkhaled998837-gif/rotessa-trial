"""The handler for the pay periods nobody has paid."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_run_owed as view_render
from rotessa.domain import pay_run_owed as owed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay run owed report."""
    parser = actions.add_parser(
        "pay-run-owed", help="which pay periods are unpaid, and how long each has been waiting"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_pay_run_owed)


def handle_pay_run_owed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = owed_rules.pay_run_owed(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "carers": row.carers,
                "minutes": row.minutes,
                "owed_cents": row.owed_cents,
                "waiting_days": row.waiting_days,
            }
            for row in report.rows
        ],
        view_render.pay_run_owed_csv(report) if args.csv else view_render.pay_run_owed_text(report),
    )
    return 0
