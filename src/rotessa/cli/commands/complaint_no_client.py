"""The handler for the complaints with no client attached."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_no_client as view_render
from rotessa.domain import complaint_no_client as client_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint no client report."""
    parser = common.add_window(
        actions,
        "complaint-no-client",
        "which complaints name no client",
        handle_complaint_no_client,
    )
    common.add_csv(parser)


def handle_complaint_no_client(ctx: CliContext, args: argparse.Namespace) -> int:
    report = client_rules.complaint_no_client(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "received_on": row.received_on.isoformat(),
                "raised_by": row.raised_by,
                "state": row.state,
            }
            for row in report.rows
        ],
        view_render.complaint_no_client_csv(report)
        if args.csv
        else view_render.complaint_no_client_text(report),
    )
    return 0
