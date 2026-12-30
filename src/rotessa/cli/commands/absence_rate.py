"""The handler for absence rates per carer."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_rate as view_render
from rotessa.domain import absence_rate as rate_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence rate report."""
    parser = common.add_window(
        actions,
        "absence-rate",
        "days lost against the days each carer was rostered",
        handle_absence_rate,
    )
    common.add_csv(parser)


def handle_absence_rate(ctx: CliContext, args: argparse.Namespace) -> int:
    report = rate_rules.absence_rate(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "name": row.carer_name,
                "rostered_days": row.rostered_days,
                "lost_days": row.lost_days,
                "rate_bp": row.rate_bp,
            }
            for row in report.carers
        ],
        view_render.absence_rate_csv(report) if args.csv else view_render.absence_rate_text(report),
    )
    return 0
