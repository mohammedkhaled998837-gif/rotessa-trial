"""The handler for the visits that fall inside a pause."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import visit_during_pause as view_render
from rotessa.domain import visit_during_pause as pause_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the visit during pause report."""
    parser = common.add_window(
        actions,
        "visit-during-pause",
        "which visits fall inside a pause on the client's care",
        handle_visit_during_pause,
    )
    common.add_csv(parser)


def handle_visit_during_pause(ctx: CliContext, args: argparse.Namespace) -> int:
    report = pause_rules.visit_during_pause(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "visit_id": row.visit_id,
                "client_reference": row.client_reference,
                "visit_date": row.visit_date.isoformat(),
                "pause_start": row.pause_start.isoformat(),
                "pause_end": row.pause_end.isoformat(),
                "reason": row.reason,
            }
            for row in report.rows
        ],
        view_render.visit_during_pause_csv(report)
        if args.csv
        else view_render.visit_during_pause_text(report),
    )
    return 0
