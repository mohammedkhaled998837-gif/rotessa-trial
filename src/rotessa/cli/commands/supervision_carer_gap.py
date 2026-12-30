"""The handler for the supervision waits by carer."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_carer_gap as view_render
from rotessa.domain import supervision_carer_gap as gap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision carer gap report."""
    parser = common.add_window(
        actions,
        "supervision-carer-gap",
        "how long each carer waited between supervisions, named per carer",
        handle_supervision_carer_gap,
    )
    common.add_csv(parser)


def handle_supervision_carer_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.supervision_carer_gap(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "held": row.held,
                "gaps": row.gaps,
                "mean_gap_days": row.mean_gap,
                "longest_gap_days": row.longest_gap,
            }
            for row in report.rows
        ],
        view_render.supervision_carer_gap_csv(report)
        if args.csv
        else view_render.supervision_carer_gap_text(report),
    )
    return 0
