"""The handler for the visits no plan line asked for."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_without_plan_line as view_render
from rotessa.domain import visit_without_plan_line as line_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit without plan line report."""
    parser = common.add_window(
        actions,
        "visit-without-plan-line",
        "which visits to a planned client no plan line asked for",
        handle_visit_without_plan_line,
    )
    common.add_csv(parser)


def handle_visit_without_plan_line(ctx: CliContext, args: argparse.Namespace) -> int:
    report = line_rules.visit_without_plan_line(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "task": row.task,
                "minutes": row.minutes,
                "state": row.state,
            }
            for row in report.rows
        ],
        view_render.visit_without_plan_line_csv(report)
        if args.csv
        else view_render.visit_without_plan_line_text(report),
    )
    return 0
