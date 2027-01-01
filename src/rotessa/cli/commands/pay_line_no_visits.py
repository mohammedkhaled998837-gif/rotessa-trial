"""The handler for the pay lines that pay for nothing."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_line_no_visits as view_render
from rotessa.domain import pay_line_no_visits as visits_rules


def handle_pay_line_no_visits(ctx: CliContext, args: argparse.Namespace) -> int:
    report = visits_rules.pay_line_no_visits(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "pay_line_id": row.pay_line_id,
                "carer_reference": row.carer_reference,
                "period_start": row.period_start.isoformat(),
                "period_end": row.period_end.isoformat(),
                "amount_cents": row.amount_cents,
            }
            for row in report.rows
        ],
        view_render.pay_line_no_visits_csv(report)
        if args.csv
        else view_render.pay_line_no_visits_text(report),
    )
    return 0


register = common.report(
    "pay-line-no-visits",
    "which live pay lines pay money for no visits",
    handle_pay_line_no_visits,
    dates="window",
)
