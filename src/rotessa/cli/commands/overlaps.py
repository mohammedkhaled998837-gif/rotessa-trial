"""The handler for visits one carer is booked on at the same time."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import overlaps as view_render
from rotessa.domain import overlaps as overlap_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the overlapping visits report."""
    parser = common.add_window(
        actions,
        "overlaps",
        "visits one carer is booked on at the same time",
        handle_overlaps,
    )
    common.add_csv(parser)


def handle_overlaps(ctx: CliContext, args: argparse.Namespace) -> int:
    report = overlap_rules.overlaps(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "day": row.day.isoformat(),
                "first_client": row.first_client,
                "first_window": row.first_window,
                "second_client": row.second_client,
                "second_window": row.second_window,
                "minutes": row.minutes,
                "pay_cents": row.pay_cents,
            }
            for row in report.rows
        ],
        view_render.overlaps_csv(report) if args.csv else view_render.overlaps_text(report),
    )
    return 0
