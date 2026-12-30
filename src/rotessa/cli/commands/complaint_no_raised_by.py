"""The handler for the complaints with nobody attached."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_no_raised_by as view_render
from rotessa.domain import complaint_no_raised_by as raiser_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint no raised by report."""
    parser = common.add_window(
        actions,
        "complaint-no-raised-by",
        "which complaints do not say who raised them",
        handle_complaint_no_raised_by,
    )
    common.add_csv(parser)


def handle_complaint_no_raised_by(ctx: CliContext, args: argparse.Namespace) -> int:
    report = raiser_rules.complaint_no_raised_by(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "client_reference": row.client_reference,
                "received_on": row.received_on.isoformat(),
                "state": row.state,
                "summary": row.summary,
            }
            for row in report.rows
        ],
        view_render.complaint_no_raised_by_csv(report)
        if args.csv
        else view_render.complaint_no_raised_by_text(report),
    )
    return 0
