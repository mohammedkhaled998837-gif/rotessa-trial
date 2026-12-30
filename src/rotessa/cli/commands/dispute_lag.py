"""The handler for how long a funder's query takes to settle."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import dispute_lag as view_render
from rotessa.domain import dispute_lag as lag_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the dispute lag report."""
    parser = common.add_window(
        actions, "dispute-lag", "how long a funder's query takes to settle", handle_dispute_lag
    )
    common.add_csv(parser)


def handle_dispute_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lag_rules.dispute_lag(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "invoice_number": row.invoice_number,
                "amount_cents": row.amount_cents,
                "opened_on": row.opened_on.isoformat(),
                "resolved_on": row.resolved_on.isoformat(),
                "days": row.days,
                "outcome": row.outcome,
            }
            for row in report.rows
        ],
        view_render.dispute_lag_csv(report) if args.csv else view_render.dispute_lag_text(report),
    )
    return 0
