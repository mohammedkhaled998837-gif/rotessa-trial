"""The handler for the carers left off a pay run."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_missing as view_render
from rotessa.domain import pay_missing as missing_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the missing pay line report."""
    parser = common.add_window(
        actions,
        "pay-missing",
        "which carers with delivered care have no pay line",
        handle_pay_missing,
    )
    common.add_csv(parser)


def handle_pay_missing(ctx: CliContext, args: argparse.Namespace) -> int:
    report = missing_rules.pay_missing(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "visits": row.visits,
                "minutes": row.minutes,
            }
            for row in report.rows
        ],
        view_render.pay_missing_csv(report) if args.csv else view_render.pay_missing_text(report),
    )
    return 0
