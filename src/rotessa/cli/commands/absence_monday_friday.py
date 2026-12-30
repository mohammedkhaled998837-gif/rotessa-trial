"""The handler for the absences that bracket the weekend."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_monday_friday as view_render
from rotessa.domain import absence_monday_friday as shape_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence monday friday report."""
    parser = common.add_window(
        actions,
        "absence-monday-friday",
        "which absences start on a Monday or end on a Friday",
        handle_absence_monday_friday,
    )
    common.add_csv(parser)


def handle_absence_monday_friday(ctx: CliContext, args: argparse.Namespace) -> int:
    report = shape_rules.absence_monday_friday(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "starts_on": row.starts_on.isoformat(),
                "ends_on": "" if row.ends_on is None else row.ends_on.isoformat(),
                "starts_week": row.starts_week,
                "ends_week": row.ends_week,
            }
            for row in report.rows
        ],
        view_render.absence_monday_friday_csv(report)
        if args.csv
        else view_render.absence_monday_friday_text(report),
    )
    return 0
