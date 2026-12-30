"""The handler for medication events dated before the medicine started."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_event_before_start as view_render
from rotessa.domain import medication_event_before_start as medication_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication event before start report."""
    parser = common.add_window(
        actions,
        "medication-event-before-start",
        "which rounds are dated before the medicine started",
        handle_medication_event_before_start,
    )
    common.add_csv(parser)


def handle_medication_event_before_start(ctx: CliContext, args: argparse.Namespace) -> int:
    report = medication_rules.medication_event_before_start(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "event_id": row.event_id,
                "medication_id": row.medication_id,
                "name": row.name,
                "client_reference": row.client_reference,
                "due_on": row.due_on.isoformat(),
                "starts_on": row.starts_on.isoformat(),
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.medication_event_before_start_csv(report)
        if args.csv
        else view_render.medication_event_before_start_text(report),
    )
    return 0
