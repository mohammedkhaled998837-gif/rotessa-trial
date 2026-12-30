"""The handler for the visits booked to an absent carer."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_during_absence as view_render
from rotessa.domain import visit_during_absence as clash_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit during absence report."""
    parser = common.add_window(
        actions,
        "visit-during-absence",
        "which visits are booked to a carer who was away that day",
        handle_visit_during_absence,
    )
    common.add_csv(parser)


def handle_visit_during_absence(ctx: CliContext, args: argparse.Namespace) -> int:
    report = clash_rules.visit_during_absence(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "carer_reference": row.carer_reference,
                "visit_date": row.visit_date.isoformat(),
                "minutes": row.minutes,
                "absence_kind": row.absence_kind,
            }
            for row in report.rows
        ],
        view_render.visit_during_absence_csv(report)
        if args.csv
        else view_render.visit_during_absence_text(report),
    )
    return 0
