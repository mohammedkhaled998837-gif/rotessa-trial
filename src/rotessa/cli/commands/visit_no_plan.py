"""The handler for the visits with no plan line."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_no_plan as view_render
from rotessa.domain import visit_no_plan as unplanned_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit no plan report."""
    parser = common.add_window(
        actions,
        "visit-no-plan",
        "which visits have no plan line behind them",
        handle_visit_no_plan,
    )
    common.add_csv(parser)


def handle_visit_no_plan(ctx: CliContext, args: argparse.Namespace) -> int:
    report = unplanned_rules.visit_no_plan(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "window": row.window,
                "minutes": row.minutes,
                "state": row.state,
            }
            for row in report.rows
        ],
        view_render.visit_no_plan_csv(report)
        if args.csv
        else view_render.visit_no_plan_text(report),
    )
    return 0
