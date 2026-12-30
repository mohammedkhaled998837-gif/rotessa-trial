"""The handler for complaints acknowledged after they closed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_acknowledged_after_close as view_render
from rotessa.domain import complaint_acknowledged_after_close as complaint_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint acknowledged after close report."""
    parser = common.add_window(
        actions,
        "complaint-acknowledged-after-close",
        "which complaints were acknowledged after they closed",
        handle_complaint_acknowledged_after_close,
    )
    common.add_csv(parser)


def handle_complaint_acknowledged_after_close(ctx: CliContext, args: argparse.Namespace) -> int:
    report = complaint_rules.complaint_acknowledged_after_close(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "complaint_id": row.complaint_id,
                "reference": row.reference,
                "client_reference": row.client_reference,
                "received_on": row.received_on.isoformat(),
                "acknowledged_on": row.acknowledged_on.isoformat(),
                "closed_on": row.closed_on.isoformat(),
                "days_after": row.days_after,
            }
            for row in report.rows
        ],
        view_render.complaint_acknowledged_after_close_csv(report)
        if args.csv
        else view_render.complaint_acknowledged_after_close_text(report),
    )
    return 0
