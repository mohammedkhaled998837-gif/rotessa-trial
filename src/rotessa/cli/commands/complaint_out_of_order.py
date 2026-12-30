"""The handler for the complaints whose dates run backwards."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_out_of_order as view_render
from rotessa.domain import complaint_out_of_order as order_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint out of order report."""
    parser = common.add_window(
        actions,
        "complaint-out-of-order",
        "which complaints have dates that run backwards",
        handle_complaint_out_of_order,
    )
    common.add_csv(parser)


def handle_complaint_out_of_order(ctx: CliContext, args: argparse.Namespace) -> int:
    report = order_rules.complaint_out_of_order(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "reference": row.reference,
                "received_on": row.received_on.isoformat(),
                "acknowledged_on": ""
                if row.acknowledged_on is None
                else row.acknowledged_on.isoformat(),
                "responded_on": "" if row.responded_on is None else row.responded_on.isoformat(),
                "closed_on": "" if row.closed_on is None else row.closed_on.isoformat(),
                "problem": row.what_is_wrong,
            }
            for row in report.rows
        ],
        view_render.complaint_out_of_order_csv(report)
        if args.csv
        else view_render.complaint_out_of_order_text(report),
    )
    return 0
