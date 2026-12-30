"""The handler for the supervisions recorded with no notes."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_no_notes as view_render
from rotessa.domain import supervision_no_notes as notes_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision no notes report."""
    parser = common.add_window(
        actions,
        "supervision-no-notes",
        "which supervisions were recorded with no notes",
        handle_supervision_no_notes,
    )
    common.add_csv(parser)


def handle_supervision_no_notes(ctx: CliContext, args: argparse.Namespace) -> int:
    report = notes_rules.supervision_no_notes(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "kind": row.kind,
                "held_on": row.held_on.isoformat(),
                "supervisor": row.supervisor,
            }
            for row in report.rows
        ],
        view_render.supervision_no_notes_csv(report)
        if args.csv
        else view_render.supervision_no_notes_text(report),
    )
    return 0
