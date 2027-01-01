"""The handler for complaints closed with no closing day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_closed_no_date as view_render
from rotessa.domain import complaint_closed_no_date as closed_rules


def handle_complaint_closed_no_date(ctx: CliContext, args: argparse.Namespace) -> int:
    report = closed_rules.complaint_closed_no_date(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "complaint_id": row.complaint_id,
                "reference": row.reference,
                "client_reference": row.client_reference,
                "received_on": row.received_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.complaint_closed_no_date_csv(report)
        if args.csv
        else view_render.complaint_closed_no_date_text(report),
    )
    return 0


register = common.report(
    "complaint-closed-no-date",
    "which closed complaints record no closing day",
    handle_complaint_closed_no_date,
    dates="window",
)
