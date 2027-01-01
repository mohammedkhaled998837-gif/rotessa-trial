"""The handler for absence by day of the week."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import absence_weekday as view_render
from rotessa.domain import absence_weekday as weekday_rules


def handle_absence_weekday(ctx: CliContext, args: argparse.Namespace) -> int:
    pattern = weekday_rules.absence_by_weekday(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {"weekday": row.weekday, "spells": row.spells, "days": row.days}
            for row in pattern.weekdays
        ],
        view_render.absence_weekday_csv(pattern)
        if args.csv
        else view_render.absence_weekday_text(pattern),
    )
    return 0


register = common.report(
    "absence-weekday",
    "which days of the week carers are away on",
    handle_absence_weekday,
    dates="window",
)
