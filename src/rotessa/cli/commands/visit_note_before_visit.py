"""The handler for visit notes written before the visit started."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_note_before_visit as view_render
from rotessa.domain import visit_note_before_visit as note_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit note before visit report."""
    parser = common.add_window(
        actions,
        "visit-note-before-visit",
        "which notes were written before the visit had started",
        handle_visit_note_before_visit,
    )
    common.add_csv(parser)


def handle_visit_note_before_visit(ctx: CliContext, args: argparse.Namespace) -> int:
    report = note_rules.visit_note_before_visit(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "note_id": row.note_id,
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "recorded_at": row.recorded_at.isoformat(),
                "started_at": row.started_at.isoformat(),
                "minutes_early": row.minutes_early,
            }
            for row in report.rows
        ],
        view_render.visit_note_before_visit_csv(report)
        if args.csv
        else view_render.visit_note_before_visit_text(report),
    )
    return 0
