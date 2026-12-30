"""The handler for how long after a return the interview happens."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_interview_lag as view_render
from rotessa.domain import absence_interview_lag as lag_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the absence interview lag report."""
    parser = common.add_window(
        actions,
        "absence-interview-lag",
        "how long after a carer comes back the interview happens",
        handle_absence_interview_lag,
    )
    common.add_csv(parser)


def handle_absence_interview_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lag_rules.absence_interview_lag(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "kind": row.kind,
                "ends_on": row.ends_on.isoformat(),
                "interviewed_on": None
                if row.interviewed_on is None
                else row.interviewed_on.isoformat(),
                "days": row.days,
            }
            for row in report.rows
        ],
        view_render.absence_interview_lag_csv(report)
        if args.csv
        else view_render.absence_interview_lag_text(report),
    )
    return 0
