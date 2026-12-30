"""The handler for how long each contract's period waits to be billed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import billing_lag as view_render
from rotessa.domain import billing_lag as lag_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the billing lag report."""
    parser = common.add_window(
        actions,
        "billing-lag",
        "how long each contract's period waits to be billed",
        handle_billing_lag,
    )
    common.add_csv(parser)


def handle_billing_lag(ctx: CliContext, args: argparse.Namespace) -> int:
    report = lag_rules.billing_lag(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder_reference": row.funder_reference,
                "invoices": row.invoices,
                "median_days": row.median_days,
                "worst_days": row.worst_days,
                "billed_cents": row.billed_cents,
            }
            for row in report.rows
        ],
        view_render.billing_lag_csv(report) if args.csv else view_render.billing_lag_text(report),
    )
    return 0
