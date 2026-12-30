"""The handler for how quickly complaints were answered."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import complaint_response as view_render
from rotessa.domain import complaint_response as response_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the complaint response report."""
    parser = common.add_window(
        actions,
        "complaint-response",
        "how quickly complaints were acknowledged and answered, month by month",
        handle_complaint_response,
    )
    common.add_csv(parser)


def handle_complaint_response(ctx: CliContext, args: argparse.Namespace) -> int:
    report = response_rules.complaint_response(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "received": month.received,
                "acknowledged": month.acknowledged,
                "responded": month.responded,
                "closed": month.closed,
                "mean_acknowledge_days": month.mean_acknowledge_days,
                "mean_respond_days": month.mean_respond_days,
                "mean_close_days": month.mean_close_days,
            }
            for month in report.months
        ],
        view_render.complaint_response_csv(report)
        if args.csv
        else view_render.complaint_response_text(report),
    )
    return 0
