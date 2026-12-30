"""The handler for the late training renewals."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import training_renewed_late as view_render
from rotessa.domain import training_renewed_late as renewal_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the training renewed late report."""
    parser = common.add_window(
        actions,
        "training-renewed-late",
        "which courses were renewed only after the old certificate expired",
        handle_training_renewed_late,
    )
    common.add_csv(parser)


def handle_training_renewed_late(ctx: CliContext, args: argparse.Namespace) -> int:
    report = renewal_rules.training_renewed_late(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "course": row.course,
                "expired_on": row.expired_on.isoformat(),
                "renewed_on": row.renewed_on.isoformat(),
                "gap_days": row.gap_days,
            }
            for row in report.rows
        ],
        view_render.training_renewed_late_csv(report)
        if args.csv
        else view_render.training_renewed_late_text(report),
    )
    return 0
