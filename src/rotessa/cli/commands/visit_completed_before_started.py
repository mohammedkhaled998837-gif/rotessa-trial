"""The handler for visits completed before they started."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_completed_before_started as view_render
from rotessa.domain import visit_completed_before_started as visit_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit completed before started report."""
    parser = common.add_window(
        actions,
        "visit-completed-before-started",
        "which visits are completed before they started",
        handle_visit_completed_before_started,
    )
    common.add_csv(parser)


def handle_visit_completed_before_started(ctx: CliContext, args: argparse.Namespace) -> int:
    report = visit_rules.visit_completed_before_started(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "started_at": row.started_at.isoformat(),
                "completed_at": row.completed_at.isoformat(),
                "minutes_backwards": row.minutes_backwards,
            }
            for row in report.rows
        ],
        view_render.visit_completed_before_started_csv(report)
        if args.csv
        else view_render.visit_completed_before_started_text(report),
    )
    return 0
