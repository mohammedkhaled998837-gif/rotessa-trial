"""The handler for the visits whose minutes and window disagree."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_duration_mismatch as view_render
from rotessa.domain import visit_duration_mismatch as duration_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit duration mismatch report."""
    parser = common.add_window(
        actions,
        "visit-duration-mismatch",
        "which visits are worth minutes their own window does not support",
        handle_visit_duration_mismatch,
    )
    common.add_csv(parser)


def handle_visit_duration_mismatch(ctx: CliContext, args: argparse.Namespace) -> int:
    report = duration_rules.visit_duration_mismatch(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "start_minute": row.start_minute,
                "end_minute": row.end_minute,
                "minutes": row.minutes,
                "window_minutes": row.window_minutes,
            }
            for row in report.rows
        ],
        view_render.visit_duration_mismatch_csv(report)
        if args.csv
        else view_render.visit_duration_mismatch_text(report),
    )
    return 0
