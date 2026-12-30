"""The handler for pay lines that do not match their minutes at the rate."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import pay_line_rate_mismatch as view_render
from rotessa.domain import pay_line_rate_mismatch as mismatch_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the pay line rate mismatch report."""
    parser = common.add_window(
        actions,
        "pay-line-rate-mismatch",
        "which pay lines are not their minutes at the carer's rate",
        handle_pay_line_rate_mismatch,
    )
    common.add_csv(parser)


def handle_pay_line_rate_mismatch(ctx: CliContext, args: argparse.Namespace) -> int:
    report = mismatch_rules.pay_line_rate_mismatch(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "pay_line_id": row.pay_line_id,
                "carer_reference": row.carer_reference,
                "period_end": row.period_end.isoformat(),
                "minutes": row.minutes,
                "amount_cents": row.amount_cents,
                "expected_cents": row.expected_cents,
                "difference_cents": row.difference_cents,
            }
            for row in report.rows
        ],
        view_render.pay_line_rate_mismatch_csv(report)
        if args.csv
        else view_render.pay_line_rate_mismatch_text(report),
    )
    return 0
