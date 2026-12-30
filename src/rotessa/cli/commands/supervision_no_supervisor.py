"""The handler for the supervisions with nobody named."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_no_supervisor as view_render
from rotessa.domain import supervision_no_supervisor as name_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision no supervisor report."""
    parser = common.add_window(
        actions,
        "supervision-no-supervisor",
        "which supervisions name nobody who held them",
        handle_supervision_no_supervisor,
    )
    common.add_csv(parser)


def handle_supervision_no_supervisor(ctx: CliContext, args: argparse.Namespace) -> int:
    report = name_rules.supervision_no_supervisor(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "supervision_id": row.supervision_id,
                "carer_reference": row.carer_reference,
                "held_on": row.held_on.isoformat(),
                "kind": row.kind,
                "next_due_on": row.next_due_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.supervision_no_supervisor_csv(report)
        if args.csv
        else view_render.supervision_no_supervisor_text(report),
    )
    return 0
