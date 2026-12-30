"""The handler for medication events dated after the medicine ended."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_event_after_end as view_render
from rotessa.domain import medication_event_after_end as medication_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication event after end report."""
    parser = common.add_window(
        actions,
        "medication-event-after-end",
        "which rounds are dated after the medicine ended",
        handle_medication_event_after_end,
    )
    common.add_csv(parser)


def handle_medication_event_after_end(ctx: CliContext, args: argparse.Namespace) -> int:
    report = medication_rules.medication_event_after_end(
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
                "ends_on": row.ends_on.isoformat(),
                "days_late": row.days_late,
            }
            for row in report.rows
        ],
        view_render.medication_event_after_end_csv(report)
        if args.csv
        else view_render.medication_event_after_end_text(report),
    )
    return 0
