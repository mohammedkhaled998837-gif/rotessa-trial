"""The handler for incidents closed with no closing day."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_closed_no_date as view_render
from rotessa.domain import incident_closed_no_date as closed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident closed without a date report."""
    parser = common.add_window(
        actions,
        "incident-closed-no-date",
        "which closed incidents record no closing day",
        handle_incident_closed_no_date,
    )
    common.add_csv(parser)


def handle_incident_closed_no_date(ctx: CliContext, args: argparse.Namespace) -> int:
    report = closed_rules.incident_closed_no_date(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "occurred_on": row.occurred_on.isoformat(),
                "severity": row.severity,
            }
            for row in report.rows
        ],
        view_render.incident_closed_no_date_csv(report)
        if args.csv
        else view_render.incident_closed_no_date_text(report),
    )
    return 0
