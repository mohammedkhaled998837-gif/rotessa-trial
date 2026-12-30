"""The handler for the completed visits with no note."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_no_note as view_render
from rotessa.domain import visit_no_note as note_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit no note report."""
    parser = common.add_window(
        actions,
        "visit-no-note",
        "which carers finished visits without writing down what happened",
        handle_visit_no_note,
    )
    common.add_csv(parser)


def handle_visit_no_note(ctx: CliContext, args: argparse.Namespace) -> int:
    report = note_rules.visit_no_note(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "without_note": row.without_note,
                "completed": row.completed,
                "share": None if row.share is None else round(row.share, 3),
            }
            for row in report.rows
        ],
        view_render.visit_no_note_csv(report)
        if args.csv
        else view_render.visit_no_note_text(report),
    )
    return 0
