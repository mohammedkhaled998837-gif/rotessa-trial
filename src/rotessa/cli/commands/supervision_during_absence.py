"""The handler for the supervisions held while the carer was away."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_during_absence as view_render
from rotessa.domain import supervision_during_absence as absence_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision during absence report."""
    parser = common.add_window(
        actions,
        "supervision-during-absence",
        "which supervisions are recorded on a day the carer was away",
        handle_supervision_during_absence,
    )
    common.add_csv(parser)


def handle_supervision_during_absence(ctx: CliContext, args: argparse.Namespace) -> int:
    report = absence_rules.supervision_during_absence(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "supervision_id": row.supervision_id,
                "carer_reference": row.carer_reference,
                "held_on": row.held_on.isoformat(),
                "kind": row.kind,
                "absence_start": row.absence_start.isoformat(),
                "absence_end": row.absence_end.isoformat(),
                "absence_kind": row.absence_kind,
            }
            for row in report.rows
        ],
        view_render.supervision_during_absence_csv(report)
        if args.csv
        else view_render.supervision_during_absence_text(report),
    )
    return 0
