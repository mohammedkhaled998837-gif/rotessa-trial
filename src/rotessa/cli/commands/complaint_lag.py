"""The handler for how long a complaint takes to answer and to close."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_lag as view_render
from rotessa.domain import complaint_lag as lag_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint lag report."""
    parser = common.add_window(
        actions,
        "complaint-lag",
        "how long a complaint takes to answer, and to close",
        handle_complaint_lag,
    )
    common.add_csv(parser)


def handle_complaint_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lag_rules.complaint_lag(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "received_on": row.received_on.isoformat(),
                "outcome": row.outcome,
                "state": row.state,
                "acknowledged_days": row.acknowledged_days,
                "responded_days": row.responded_days,
                "closed_days": row.closed_days,
            }
            for row in report.rows
        ],
        view_render.complaint_lag_csv(report)
        if args.csv
        else view_render.complaint_lag_text(report),
    )
    return 0
