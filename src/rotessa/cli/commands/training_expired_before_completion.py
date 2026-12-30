"""The handler for courses that ran out before they were completed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_expired_before_completion as view_render
from rotessa.domain import training_expired_before_completion as training_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training expired before completion report."""
    parser = common.add_window(
        actions,
        "training-expired-before-completion",
        "which courses ran out before they were completed",
        handle_training_expired_before_completion,
    )
    common.add_csv(parser)


def handle_training_expired_before_completion(ctx: CliContext, args: argparse.Namespace) -> int:
    report = training_rules.training_expired_before_completion(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "training_id": row.training_id,
                "carer_reference": row.carer_reference,
                "course": row.course,
                "completed_on": row.completed_on.isoformat(),
                "expires_on": row.expires_on.isoformat(),
                "days_short": row.days_short,
            }
            for row in report.rows
        ],
        view_render.training_expired_before_completion_csv(report)
        if args.csv
        else view_render.training_expired_before_completion_text(report),
    )
    return 0
