"""The handler for how far apart supervision conversations fall."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_interval as view_render
from rotessa.domain import supervision_interval as interval_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision interval report."""
    parser = common.add_window(
        actions,
        "supervision-interval",
        "how far apart each carer's supervision conversations fall",
        handle_supervision_interval,
    )
    common.add_csv(parser)


def handle_supervision_interval(ctx: CliContext, args: argparse.Namespace) -> int:
    report = interval_rules.supervision_interval(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "conversations": row.conversations,
                "average_gap_days": row.average_gap_days,
                "last_held": None if row.last_held_on is None else row.last_held_on.isoformat(),
            }
            for row in report.carers
        ],
        view_render.supervision_interval_csv(report)
        if args.csv
        else view_render.supervision_interval_text(report),
    )
    return 0
