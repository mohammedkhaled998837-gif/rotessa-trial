"""The handler for the doses with no visit."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_event_no_visit as view_render
from rotessa.domain import medication_event_no_visit as dose_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication event no visit report."""
    parser = common.add_window(
        actions,
        "medication-event-no-visit",
        "which doses are recorded with no visit behind them",
        handle_medication_event_no_visit,
    )
    common.add_csv(parser)


def handle_medication_event_no_visit(ctx: CliContext, args: argparse.Namespace) -> int:
    report = dose_rules.medication_event_no_visit(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "event_id": row.event_id,
                "client_reference": row.client_reference,
                "medicine": row.medicine,
                "due_on": row.due_on.isoformat(),
                "outcome": row.outcome,
                "recorded_by": row.recorded_by,
            }
            for row in report.rows
        ],
        view_render.medication_event_no_visit_csv(report)
        if args.csv
        else view_render.medication_event_no_visit_text(report),
    )
    return 0
