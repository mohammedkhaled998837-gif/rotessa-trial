"""The handler for how wide the pay rates run inside each kind of contract."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_spread as view_render
from rotessa.domain import pay_spread as spread_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay spread report."""
    parser = actions.add_parser(
        "pay-spread", help="how wide the pay rates run inside each kind of contract"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_pay_spread)


def handle_pay_spread(ctx: CliContext, args: argparse.Namespace) -> int:
    report = spread_rules.pay_spread(ctx.database)
    ctx.emit(
        [
            {
                "employment": row.employment,
                "carers": row.carers,
                "lowest_cents": row.lowest_cents,
                "median_cents": row.median_cents,
                "highest_cents": row.highest_cents,
                "spread_cents": row.spread_cents,
                "spread_bp": row.spread_bp,
            }
            for row in report.rows
        ],
        view_render.pay_spread_csv(report) if args.csv else view_render.pay_spread_text(report),
    )
    return 0
