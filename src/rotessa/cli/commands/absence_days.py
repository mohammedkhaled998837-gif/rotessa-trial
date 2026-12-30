"""The handler for the carer days lost to absence report."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_days as view_render
from rotessa.domain import absence_days as absence_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence days report."""
    parser = common.add_window(
        actions,
        "absence-days",
        "how many carer days each month lost to absence, and how many carers were away",
        handle_absence_days,
    )
    common.add_csv(parser)


def handle_absence_days(ctx: CliContext, args: argparse.Namespace) -> int:
    report = absence_rules.absence_days(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "absences": month.absences,
                "days_lost": month.days_lost,
                "carers": month.carers,
                "open_absences": month.open_absences,
                "average_days": month.average_days,
            }
            for month in report.months
        ],
        view_render.absence_days_csv(report) if args.csv else view_render.absence_days_text(report),
    )
    return 0
