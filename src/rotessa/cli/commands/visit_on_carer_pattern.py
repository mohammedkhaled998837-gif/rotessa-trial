"""The handler for the visits booked on a carer's never-work day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_on_carer_pattern as view_render
from rotessa.domain import visit_on_carer_pattern as pattern_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit on carer pattern report."""
    parser = common.add_window(
        actions,
        "visit-on-carer-pattern",
        "which visits are booked on a day their carer never works",
        handle_visit_on_carer_pattern,
    )
    common.add_csv(parser)


def handle_visit_on_carer_pattern(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pattern_rules.visit_on_carer_pattern(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "carer_reference": row.carer_reference,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "weekday": row.weekday,
                "note": row.note,
            }
            for row in report.rows
        ],
        view_render.visit_on_carer_pattern_csv(report)
        if args.csv
        else view_render.visit_on_carer_pattern_text(report),
    )
    return 0
