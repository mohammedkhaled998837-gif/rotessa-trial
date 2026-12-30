"""The handler for the supervisions with a next date that runs backwards."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_next_due_early as view_render
from rotessa.domain import supervision_next_due_early as due_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision next due early report."""
    parser = common.add_window(
        actions,
        "supervision-next-due-early",
        "which supervisions ask for the next session before the one recorded",
        handle_supervision_next_due_early,
    )
    common.add_csv(parser)


def handle_supervision_next_due_early(ctx: CliContext, args: argparse.Namespace) -> int:
    report = due_rules.supervision_next_due_early(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "supervision_id": row.supervision_id,
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "held_on": row.held_on.isoformat(),
                "next_due_on": row.next_due_on.isoformat(),
                "days_backwards": row.days_backwards,
            }
            for row in report.rows
        ],
        view_render.supervision_next_due_early_csv(report)
        if args.csv
        else view_render.supervision_next_due_early_text(report),
    )
    return 0
