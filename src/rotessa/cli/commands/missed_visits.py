"""The handler for the visits that never happened."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import missed_visits as view_render
from rotessa.domain import missed_visits as missed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the missed visits report."""
    parser = common.add_window(
        actions,
        "missed-visits",
        "which visits were due and never delivered, month by month, and what they cost in hours",
        handle_missed_visits,
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_csv(parser)


def handle_missed_visits(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = missed_rules.missed_visits(ctx.database, start=args.start, end=args.end, as_of=as_of)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "missed": month.missed,
                "minutes": month.minutes,
                "hours": round(month.hours, 2),
                "clients": month.clients,
                "visits": month.visits,
                "share": None if month.share is None else round(month.share, 3),
            }
            for month in report.months
        ],
        view_render.missed_visits_csv(report)
        if args.csv
        else view_render.missed_visits_text(report),
    )
    return 0
