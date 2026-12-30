"""The handler for how long after a visit its note was written."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import note_lag as view_render
from rotessa.domain import note_lag as lag_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the note lag report."""
    parser = common.add_window(
        actions, "note-lag", "how long after a visit its note was written", handle_note_lag
    )
    common.add_csv(parser)


def handle_note_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lag_rules.note_lag(ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone())
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "visits": row.visits,
                "noted": row.noted,
                "missing": row.missing,
                "same_day": row.same_day,
                "late": row.late,
                "median_days": row.median_days,
                "worst_days": row.worst_days,
            }
            for row in report.rows
        ],
        view_render.note_lag_csv(report) if args.csv else view_render.note_lag_text(report),
    )
    return 0
