"""The handler for what kind of incident each month held."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_category_mix as view_render
from rotessa.domain import incident_category_mix as category_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident category report."""
    parser = common.add_window(
        actions,
        "incident-category-mix",
        "what kind of incident each month held, and which kind carried it",
        handle_incident_category_mix,
    )
    common.add_csv(parser)


def handle_incident_category_mix(ctx: CliContext, args: argparse.Namespace) -> int:
    report = category_rules.incident_category_mix(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "incidents": month.incidents,
                "clients": month.clients,
                "categories": [
                    {"category": category, "incidents": count}
                    for category, count in month.categories
                ],
            }
            for month in report.months
        ],
        view_render.incident_category_mix_csv(report)
        if args.csv
        else view_render.incident_category_mix_text(report),
    )
    return 0
