"""The handler for the absences that end before they start."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_ends_early as view_render
from rotessa.domain import absence_ends_early as early_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence ends early report."""
    parser = common.add_window(
        actions,
        "absence-ends-early",
        "which absences end before the day they start",
        handle_absence_ends_early,
    )
    common.add_csv(parser)


def handle_absence_ends_early(ctx: CliContext, args: argparse.Namespace) -> int:
    report = early_rules.absence_ends_early(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "absence_id": row.absence_id,
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "starts_on": row.starts_on.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "days_backwards": row.days_backwards,
            }
            for row in report.rows
        ],
        view_render.absence_ends_early_csv(report)
        if args.csv
        else view_render.absence_ends_early_text(report),
    )
    return 0
