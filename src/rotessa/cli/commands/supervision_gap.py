"""The handler for how long carers went between supervisions."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_gap as view_render
from rotessa.domain import supervision_gap as gap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision gap report."""
    parser = common.add_window(
        actions,
        "supervision-gap",
        "how long each carer went between supervisions, month by month, and who is overdue",
        handle_supervision_gap,
    )
    common.add_csv(parser)


def handle_supervision_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = gap_rules.supervision_gap(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "supervisions": month.supervisions,
                "carers": month.carers,
                "gaps": month.gaps,
                "mean_gap_days": month.mean_gap,
                "longest_gap_days": month.longest_gap,
            }
            for month in report.months
        ],
        view_render.supervision_gap_csv(report)
        if args.csv
        else view_render.supervision_gap_text(report),
    )
    return 0
