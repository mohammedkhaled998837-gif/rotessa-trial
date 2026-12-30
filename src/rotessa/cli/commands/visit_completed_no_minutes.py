"""The handler for completed visits with no delivered minutes."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_completed_no_minutes as view_render
from rotessa.domain import visit_completed_no_minutes as completed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the completed visits with no delivered minutes report."""
    parser = common.add_window(
        actions,
        "visit-completed-no-minutes",
        "which completed visits record no delivered minutes",
        handle_visit_completed_no_minutes,
    )
    common.add_csv(parser)


def handle_visit_completed_no_minutes(ctx: CliContext, args: argparse.Namespace) -> int:
    report = completed_rules.visit_completed_no_minutes(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "visit_date": row.visit_date.isoformat(),
                "carer_reference": row.carer_reference,
                "client_reference": row.client_reference,
                "minutes_booked": row.minutes_booked,
            }
            for row in report.rows
        ],
        view_render.visit_completed_no_minutes_csv(report)
        if args.csv
        else view_render.visit_completed_no_minutes_text(report),
    )
    return 0
