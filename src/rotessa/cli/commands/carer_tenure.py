"""The handler for how long each carer has been on the books."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import carer_tenure as view_render
from rotessa.domain import carer_tenure as tenure_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the carer tenure report."""
    parser = common.add_window(
        actions,
        "carer-tenure",
        "how long each carer has been on the books, and what they delivered",
        handle_carer_tenure,
    )
    common.add_csv(parser)


def handle_carer_tenure(ctx: CliContext, args: argparse.Namespace) -> int:
    report = tenure_rules.carer_tenure(
        ctx.database, start=args.start, end=args.end, zone=ctx.clock.zone()
    )
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "status": row.status,
                "joined_on": row.joined_on.isoformat(),
                "months": row.months,
                "delivered_minutes": row.delivered_minutes,
                "pay_cents": row.pay_cents,
            }
            for row in report.rows
        ],
        view_render.carer_tenure_csv(report) if args.csv else view_render.carer_tenure_text(report),
    )
    return 0
