"""The handler for what was written off by reason."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import write_off_reasons as view_render
from rotessa.domain import write_off_reasons as reason_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the write-off reasons report."""
    parser = common.add_window(
        actions,
        "write-off-reasons",
        "what the agency gave up on collecting, by the reason written down, month by month",
        handle_write_off_reasons,
    )
    common.add_csv(parser)


def handle_write_off_reasons(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reason_rules.write_off_reasons(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "reason": row.reason,
                "write_offs": row.write_offs,
                "amount_cents": row.amount_cents,
                "month_total_cents": row.month_total_cents,
                "share": round(row.share, 3),
            }
            for row in report.rows
        ],
        view_render.write_off_reasons_csv(report)
        if args.csv
        else view_render.write_off_reasons_text(report),
    )
    return 0
