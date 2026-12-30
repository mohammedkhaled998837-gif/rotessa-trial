"""The handler for the visits on the rota twice."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_duplicate as view_render
from rotessa.domain import visit_duplicate as duplicate_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit duplicate report."""
    parser = common.add_window(
        actions,
        "visit-duplicate",
        "which clients are on the rota twice at the same time",
        handle_visit_duplicate,
    )
    common.add_csv(parser)


def handle_visit_duplicate(ctx: CliContext, args: argparse.Namespace) -> int:
    report = duplicate_rules.visit_duplicate(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "start_minute": row.start_minute,
                "end_minute": row.end_minute,
                "visits": row.visits,
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.visit_duplicate_csv(report)
        if args.csv
        else view_render.visit_duplicate_text(report),
    )
    return 0
