"""The handler for how much of the money that came in went back out."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import refund_share as view_render
from rotessa.domain import refund_share as share_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the refund share report."""
    parser = common.add_window(
        actions, "refund-share", "how much of the money that came in went back out", handle_refund
    )
    common.add_csv(parser)


def handle_refund(ctx: CliContext, args: argparse.Namespace) -> int:
    report = share_rules.refund_share(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "refunds": month.refunds,
                "refunded_cents": month.refunded_cents,
                "received_cents": month.received_cents,
                "share_bp": month.share_bp,
            }
            for month in report.months
        ],
        view_render.refund_share_csv(report) if args.csv else view_render.refund_share_text(report),
    )
    return 0
