"""The handler for how serious each month's incidents were."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_severity as view_render
from rotessa.domain import incident_severity as severity_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident severity report."""
    parser = common.add_window(
        actions,
        "incident-severity",
        "how serious each month's incidents were, and what share of them was high",
        handle_incident_severity,
    )
    common.add_csv(parser)


def handle_incident_severity(ctx: CliContext, args: argparse.Namespace) -> int:
    report = severity_rules.incident_severity(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": month.month_start.isoformat()[:7],
                "incidents": month.incidents,
                "high": month.high,
                "medium": month.medium,
                "low": month.low,
                "clients": month.clients,
                "high_share": month.high_share,
            }
            for month in report.months
        ],
        view_render.incident_severity_csv(report)
        if args.csv
        else view_render.incident_severity_text(report),
    )
    return 0
