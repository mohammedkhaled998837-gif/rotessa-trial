"""The handler for how much of the team's absence one carer accounts for."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_share as view_render
from rotessa.domain import absence_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence share report."""
    parser = common.add_window(
        actions,
        "absence-share",
        "how much of the team's absence one carer accounts for",
        handle_share,
    )
    common.add_csv(parser)


def handle_share(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.absence_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "days": row.days,
                "share_bp": report.share_bp(row),
            }
            for row in report.carers
        ],
        view_render.absence_share_csv(report)
        if args.csv
        else view_render.absence_share_text(report),
    )
    return 0
