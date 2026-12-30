"""The handler for the complaints about clients who have left."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_after_client_left as view_render
from rotessa.domain import complaint_after_client_left as left_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint after client left report."""
    parser = common.add_window(
        actions,
        "complaint-after-client-left",
        "which complaints are about a client whose care has ended",
        handle_complaint_after_client_left,
    )
    common.add_csv(parser)


def handle_complaint_after_client_left(ctx: CliContext, args: argparse.Namespace) -> int:
    report = left_rules.complaint_after_client_left(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "client_reference": row.client_reference,
                "client_status": row.client_status,
                "received_on": row.received_on.isoformat(),
                "state": row.state,
                "outcome": row.outcome,
            }
            for row in report.rows
        ],
        view_render.complaint_after_client_left_csv(report)
        if args.csv
        else view_render.complaint_after_client_left_text(report),
    )
    return 0
