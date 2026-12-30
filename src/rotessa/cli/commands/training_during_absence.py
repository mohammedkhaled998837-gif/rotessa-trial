"""The handler for courses recorded on a day the carer was away."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_during_absence as view_render
from rotessa.domain import training_during_absence as training_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training during absence report."""
    parser = common.add_window(
        actions,
        "training-during-absence",
        "which courses were recorded on a day the carer was away",
        handle_training_during_absence,
    )
    common.add_csv(parser)


def handle_training_during_absence(ctx: CliContext, args: argparse.Namespace) -> int:
    report = training_rules.training_during_absence(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "training_id": row.training_id,
                "carer_reference": row.carer_reference,
                "course": row.course,
                "completed_on": row.completed_on.isoformat(),
                "starts_on": row.starts_on.isoformat(),
                "ends_on": row.ends_on.isoformat(),
                "kind": row.kind,
            }
            for row in report.rows
        ],
        view_render.training_during_absence_csv(report)
        if args.csv
        else view_render.training_during_absence_text(report),
    )
    return 0
