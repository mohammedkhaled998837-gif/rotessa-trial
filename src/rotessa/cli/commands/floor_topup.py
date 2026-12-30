"""The handler for what a week under the floor is worth."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import floor_topup as view_render
from rotessa.domain import floor_topup as topup_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the floor top-up report."""
    parser = common.add_window(
        actions,
        "floor-topup",
        "what the weeks that came in under a contract's floor are worth",
        handle_floor_topup,
    )
    common.add_csv(parser)


def handle_floor_topup(ctx: CliContext, args: argparse.Namespace) -> int:
    report = topup_rules.floor_topup(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "week_start": row.week_start.isoformat(),
                "shortfall_minutes": row.shortfall_minutes,
                "rate_cents": row.rate_cents,
                "value_cents": row.value_cents,
            }
            for row in report.rows
        ],
        view_render.floor_topup_csv(report) if args.csv else view_render.floor_topup_text(report),
    )
    return 0
