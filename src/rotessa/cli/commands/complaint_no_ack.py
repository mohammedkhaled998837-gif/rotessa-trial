"""The handler for the complaints nobody acknowledged."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_no_ack as view_render
from rotessa.domain import complaint_no_ack as ack_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the unacknowledged complaint report."""
    parser = common.add_window(
        actions,
        "complaint-no-ack",
        "which complaints were never acknowledged",
        handle_complaint_no_ack,
    )
    common.add_csv(parser)


def handle_complaint_no_ack(ctx: CliContext, args: argparse.Namespace) -> int:
    report = ack_rules.complaint_no_ack(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "received_on": row.received_on.isoformat(),
                "days_waiting": row.days_waiting,
                "answered": row.answered,
            }
            for row in report.rows
        ],
        view_render.complaint_no_ack_csv(report)
        if args.csv
        else view_render.complaint_no_ack_text(report),
    )
    return 0
