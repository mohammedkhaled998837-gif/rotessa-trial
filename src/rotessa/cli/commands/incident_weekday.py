"""The handler for incidents by day of the week."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_weekday as view_render
from rotessa.domain import incident_weekday as weekday_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident weekday report."""
    parser = common.add_window(
        actions,
        "incident-weekday",
        "which days of the week incidents happen on",
        handle_incident_weekday,
    )
    common.add_csv(parser)


def handle_incident_weekday(ctx: CliContext, args: argparse.Namespace) -> int:
    report = weekday_rules.incident_weekday(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "weekday": day.weekday,
                "low": day.low,
                "medium": day.medium,
                "high": day.high,
                "incidents": day.incidents,
            }
            for day in report.days
        ],
        view_render.incident_weekday_csv(report)
        if args.csv
        else view_render.incident_weekday_text(report),
    )
    return 0
