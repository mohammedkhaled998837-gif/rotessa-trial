"""The handler for the closed complaints with no outcome."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_no_outcome as view_render
from rotessa.domain import complaint_no_outcome as outcome_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint no outcome report."""
    parser = common.add_window(
        actions,
        "complaint-no-outcome",
        "which closed complaints say nothing about how they ended",
        handle_complaint_no_outcome,
    )
    common.add_csv(parser)


def handle_complaint_no_outcome(ctx: CliContext, args: argparse.Namespace) -> int:
    report = outcome_rules.complaint_no_outcome(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "client_reference": row.client_reference,
                "received_on": row.received_on.isoformat(),
                "closed_on": row.closed_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.complaint_no_outcome_csv(report)
        if args.csv
        else view_render.complaint_no_outcome_text(report),
    )
    return 0
