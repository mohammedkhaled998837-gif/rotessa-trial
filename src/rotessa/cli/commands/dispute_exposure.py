"""The handler for what is held in open queries."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_exposure as view_render
from rotessa.domain import dispute_exposure as exposure_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute exposure report."""
    parser = actions.add_parser(
        "dispute-exposure", help="what each contract is holding in open queries"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_dispute_exposure)


def handle_dispute_exposure(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = exposure_rules.dispute_exposure(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "disputes": row.disputes,
                "amount_cents": row.amount_cents,
                "oldest_days": row.oldest_days,
            }
            for row in report.rows
        ],
        view_render.dispute_exposure_csv(report)
        if args.csv
        else view_render.dispute_exposure_text(report),
    )
    return 0
