"""The handler for the time between one visit and the next."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_gaps as view_render
from rotessa.domain import visit_gaps as gap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the report on the time between visits."""
    parser = common.add_window(
        actions, "visit-gaps", "the time between one visit and the next", handle_visit_gaps
    )
    common.add_csv(parser)


def handle_visit_gaps(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.visit_gaps(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "gap_minutes": report.gap_minutes,
            "visits": report.visits,
            "carers": [
                {
                    "carer": row.carer_reference,
                    "days": row.days,
                    "visits": row.visits,
                    "gap_minutes": row.gap_minutes,
                    "average_gap_minutes": row.average_gap_minutes,
                }
                for row in report.carers
            ],
        },
        view_render.visit_gaps_csv(report.carers)
        if args.csv
        else view_render.visit_gaps_text(report),
    )
    return 0
