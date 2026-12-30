"""The handler for the supervisions recorded after a carer left."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_after_carer_left as view_render
from rotessa.domain import supervision_after_carer_left as left_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision after carer left report."""
    parser = common.add_window(
        actions,
        "supervision-after-carer-left",
        "which supervisions belong to a carer who has left",
        handle_supervision_after_carer_left,
    )
    common.add_csv(parser)


def handle_supervision_after_carer_left(ctx: CliContext, args: argparse.Namespace) -> int:
    report = left_rules.supervision_after_carer_left(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "supervision_id": row.supervision_id,
                "carer_reference": row.carer_reference,
                "carer_status": row.carer_status,
                "held_on": row.held_on.isoformat(),
                "kind": row.kind,
                "supervisor": row.supervisor,
            }
            for row in report.rows
        ],
        view_render.supervision_after_carer_left_csv(report)
        if args.csv
        else view_render.supervision_after_carer_left_text(report),
    )
    return 0
