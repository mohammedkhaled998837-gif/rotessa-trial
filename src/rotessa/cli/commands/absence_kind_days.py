"""The handler for which kind of absence took the days."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_kind_days as view_render
from rotessa.domain import absence_kind_days as kind_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence kind days report."""
    parser = common.add_window(
        actions,
        "absence-kind-days",
        "which kind of absence took the carer days each month, sickness read apart from the rest",
        handle_absence_kind_days,
    )
    common.add_csv(parser)


def handle_absence_kind_days(ctx: CliContext, args: argparse.Namespace) -> int:
    report = kind_rules.absence_kind_days(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "days": month.days,
                "kinds": [{"kind": kind, "days": days} for kind, days in month.kinds],
            }
            for month in report.months
        ],
        view_render.absence_kind_days_csv(report)
        if args.csv
        else view_render.absence_kind_days_text(report),
    )
    return 0
