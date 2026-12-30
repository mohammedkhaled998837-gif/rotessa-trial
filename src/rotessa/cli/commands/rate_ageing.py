"""The handler for how long each rate has stood."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import rate_ageing as view_render
from rotessa.domain import rate_ageing as ageing_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the rate ageing report."""
    parser = common.add_window(
        actions,
        "rate-ageing",
        "how long each rate has stood, and the money that runs through it",
        handle_rate_ageing,
    )
    parser.add_argument(
        "--side",
        choices=list(ageing_rules.SIDES),
        default="funder",
        help="which side of the agency to read (default: funder)",
    )
    common.add_csv(parser)


def handle_rate_ageing(ctx: CliContext, args: argparse.Namespace) -> int:
    report = ageing_rules.rate_ageing(ctx.database, start=args.start, end=args.end, side=args.side)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "name": row.name,
                "rate_cents": row.rate_cents,
                "last_changed_on": None
                if row.last_changed_on is None
                else row.last_changed_on.isoformat(),
                "days_since_change": row.days_since_change(as_of=report.as_of),
                "money_in_window_cents": row.money_in_window_cents,
            }
            for row in report.rows
        ],
        view_render.rate_ageing_csv(report) if args.csv else view_render.rate_ageing_text(report),
    )
    return 0
