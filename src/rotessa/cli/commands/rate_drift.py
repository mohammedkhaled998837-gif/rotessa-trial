"""The handler for clients billed off their contract's rate."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import rate_drift as view_render
from rotessa.domain import rate_drift as drift_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the billed rate drift report."""
    parser = common.add_window(
        actions,
        "rate-drift",
        "the clients whose billed hour is not the hour their contract pays",
        handle_rate_drift,
    )
    common.add_csv(parser)


def handle_rate_drift(ctx: CliContext, args: argparse.Namespace) -> int:
    report = drift_rules.rate_drift(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "minutes": row.minutes,
                "billed_cents": row.billed_cents,
                "contract_rate_cents": row.contract_rate_cents,
                "billed_per_hour_cents": row.billed_per_hour_cents,
                "drift_cents": row.drift_cents,
            }
            for row in report.rows
        ],
        view_render.rate_drift_csv(report) if args.csv else view_render.rate_drift_text(report),
    )
    return 0
