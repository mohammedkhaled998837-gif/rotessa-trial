"""The handler for how much of the team was supervised by month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_coverage as view_render
from rotessa.domain import supervision_coverage as coverage_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision coverage report."""
    parser = common.add_window(
        actions,
        "supervision-coverage",
        "how much of the team had a supervision conversation, month by month",
        handle_supervision_coverage,
    )
    common.add_csv(parser)


def handle_supervision_coverage(ctx: CliContext, args: argparse.Namespace) -> int:
    report = coverage_rules.supervision_coverage(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "conversations": row.conversations,
                "carers_supervised": row.carers_supervised,
                "carers_on_books": row.carers_on_books,
                "covered_bp": row.covered_bp,
            }
            for row in report.rows
        ],
        view_render.supervision_coverage_csv(report)
        if args.csv
        else view_render.supervision_coverage_text(report),
    )
    return 0
