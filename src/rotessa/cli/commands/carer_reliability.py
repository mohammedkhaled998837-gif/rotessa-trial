"""The handler for how often each carer's visits happen."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_reliability as view_render
from rotessa.domain import carer_reliability as reliability_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer reliability report."""
    parser = common.add_window(
        actions,
        "carer-reliability",
        "how often each carer's visits happen, and what the misses cost",
        handle_carer_reliability,
    )
    common.add_csv(parser)


def handle_carer_reliability(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reliability_rules.carer_reliability(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "rostered": row.rostered,
                "completed": row.completed,
                "missed": row.missed,
                "missed_bp": row.missed_bp,
                "missed_minutes": row.missed_minutes,
                "missed_value_cents": row.missed_value_cents,
            }
            for row in report.rows
        ],
        view_render.carer_reliability_csv(report)
        if args.csv
        else view_render.carer_reliability_text(report),
    )
    return 0
