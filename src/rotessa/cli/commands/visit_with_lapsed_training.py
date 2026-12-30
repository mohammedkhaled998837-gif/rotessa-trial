"""The handler for the visits on lapsed training."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_with_lapsed_training as view_render
from rotessa.domain import visit_with_lapsed_training as training_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit with lapsed training report."""
    parser = common.add_window(
        actions,
        "visit-with-lapsed-training",
        "which delivered visits ran on training that had expired",
        handle_visit_with_lapsed_training,
    )
    common.add_csv(parser)


def handle_visit_with_lapsed_training(ctx: CliContext, args: argparse.Namespace) -> int:
    report = training_rules.visit_with_lapsed_training(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "carer_reference": row.carer_reference,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "course": row.course,
                "expired_on": row.expired_on.isoformat(),
                "days_lapsed": row.days_lapsed,
            }
            for row in report.rows
        ],
        view_render.visit_with_lapsed_training_csv(report)
        if args.csv
        else view_render.visit_with_lapsed_training_text(report),
    )
    return 0
