"""The handler for the overlapping pay periods."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_line_period_overlap as view_render
from rotessa.domain import pay_line_period_overlap as period_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay line period overlap report."""
    parser = actions.add_parser(
        "pay-line-period-overlap",
        help="which live pay lines for one carer pay overlapping days",
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_pay_line_period_overlap)


def handle_pay_line_period_overlap(ctx: CliContext, args: argparse.Namespace) -> int:
    report = period_rules.pay_line_period_overlap(ctx.database)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "first_start": row.first_start.isoformat(),
                "first_end": row.first_end.isoformat(),
                "second_start": row.second_start.isoformat(),
                "second_end": row.second_end.isoformat(),
                "paid_cents": row.paid_cents,
            }
            for row in report.rows
        ],
        view_render.pay_line_period_overlap_csv(report)
        if args.csv
        else view_render.pay_line_period_overlap_text(report),
    )
    return 0
