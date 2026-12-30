"""The handler for the incidents with no summary."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_no_summary as view_render
from rotessa.domain import incident_no_summary as summary_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident no summary report."""
    parser = common.add_window(
        actions,
        "incident-no-summary",
        "which incidents say nothing about what happened",
        handle_incident_no_summary,
    )
    common.add_csv(parser)


def handle_incident_no_summary(ctx: CliContext, args: argparse.Namespace) -> int:
    report = summary_rules.incident_no_summary(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "occurred_on": row.occurred_on.isoformat(),
                "category": row.category,
                "severity": row.severity,
                "state": row.state,
            }
            for row in report.rows
        ],
        view_render.incident_no_summary_csv(report)
        if args.csv
        else view_render.incident_no_summary_text(report),
    )
    return 0
