"""The handler for whether a funder pays early, on time or late."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import payment_behaviour as view_render
from rotessa.domain import payment_behaviour as behaviour_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the payment behaviour report."""
    parser = common.add_window(
        actions,
        "payment-behaviour",
        "whether funders pay early, on time or late",
        handle_payment_behaviour,
    )
    common.add_csv(parser)


def handle_payment_behaviour(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = behaviour_rules.payment_behaviour(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "settled": row.settled,
                "early": row.early,
                "on_time": row.on_time,
                "late": row.late,
                "average_days": row.average_days,
                "late_bp": row.late_bp,
            }
            for row in rows
        ],
        view_render.payment_behaviour_csv(rows)
        if args.csv
        else view_render.payment_behaviour_text(rows),
    )
    return 0
