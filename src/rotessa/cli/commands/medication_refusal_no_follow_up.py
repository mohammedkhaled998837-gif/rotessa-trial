"""The handler for the refused doses nobody followed up."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import medication_refusal_no_follow_up as view_render
from rotessa.domain import medication_refusal_no_follow_up as refusal_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the medication refusal no follow up report."""
    parser = common.add_window(
        actions,
        "medication-refusal-no-follow-up",
        "which refused doses were never recorded as given again",
        handle_medication_refusal_no_follow_up,
    )
    common.add_csv(parser)


def handle_medication_refusal_no_follow_up(ctx: CliContext, args: argparse.Namespace) -> int:
    report = refusal_rules.medication_refusal_no_follow_up(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "event_id": row.event_id,
                "client_reference": row.client_reference,
                "medicine": row.medicine,
                "due_on": row.due_on.isoformat(),
                "note": row.note,
            }
            for row in report.rows
        ],
        view_render.medication_refusal_no_follow_up_csv(report)
        if args.csv
        else view_render.medication_refusal_no_follow_up_text(report),
    )
    return 0
