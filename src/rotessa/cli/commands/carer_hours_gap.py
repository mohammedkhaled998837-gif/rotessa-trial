"""The handler for the contracted hours against the delivered ones."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_hours_gap as view_render
from rotessa.domain import carer_hours_gap as gap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer hours gap report."""
    parser = common.add_window(
        actions,
        "carer-hours-gap",
        "the hours the team was contracted for against the hours it delivered",
        handle_carer_hours_gap,
    )
    common.add_csv(parser)


def handle_carer_hours_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.carer_hours_gap(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "contracted_minutes": row.contracted_minutes,
                "delivered_minutes": row.delivered_minutes,
                "gap_minutes": row.gap_minutes,
                "gap_bp": row.gap_bp,
            }
            for row in report.rows
        ],
        view_render.carer_hours_gap_csv(report)
        if args.csv
        else view_render.carer_hours_gap_text(report),
    )
    return 0
