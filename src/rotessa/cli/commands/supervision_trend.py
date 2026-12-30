"""The handler for how many supervision conversations happened a month."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import supervision_trend as view_render
from rotessa.domain import supervision_trend as trend_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the supervision trend report."""
    parser = common.add_window(
        actions,
        "supervision-trend",
        "supervision conversations month by month",
        handle_supervision_trend,
    )
    common.add_csv(parser)


def handle_supervision_trend(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = trend_rules.supervision_trend(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "conversations": row.conversations,
                "carers": row.carers,
            }
            for row in rows
        ],
        view_render.supervision_trend_csv(rows)
        if args.csv
        else view_render.supervision_trend_text(rows),
    )
    return 0
