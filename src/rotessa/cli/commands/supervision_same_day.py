"""The handler for the carers supervised twice on one day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_same_day as view_render
from rotessa.domain import supervision_same_day as same_day_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision same day report."""
    parser = common.add_window(
        actions,
        "supervision-same-day",
        "which carers are supervised twice on one day",
        handle_supervision_same_day,
    )
    common.add_csv(parser)


def handle_supervision_same_day(ctx: CliContext, args: argparse.Namespace) -> int:
    report = same_day_rules.supervision_same_day(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "held_on": row.held_on.isoformat(),
                "sessions": row.sessions,
                "kinds": row.kinds,
                "supervisors": row.supervisors,
            }
            for row in report.rows
        ],
        view_render.supervision_same_day_csv(report)
        if args.csv
        else view_render.supervision_same_day_text(report),
    )
    return 0
