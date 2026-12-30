"""The handler for the active carers with nothing in the window."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_idle as view_render
from rotessa.domain import carer_idle as idle_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer idle report."""
    parser = common.add_window(
        actions,
        "carer-idle",
        "which active carers had no visit at all in the window",
        handle_carer_idle,
    )
    common.add_csv(parser)


def handle_carer_idle(ctx: CliContext, args: argparse.Namespace) -> int:
    report = idle_rules.carer_idle(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "contracted_minutes_per_week": row.contracted_minutes_per_week,
            }
            for row in report.rows
        ],
        view_render.carer_idle_csv(report) if args.csv else view_render.carer_idle_text(report),
    )
    return 0
