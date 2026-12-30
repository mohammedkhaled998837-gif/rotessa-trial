"""The handler for the incidents closed before they happened."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_closed_early as view_render
from rotessa.domain import incident_closed_early as closure_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident closed early report."""
    parser = common.add_window(
        actions,
        "incident-closed-early",
        "which incidents were closed before the day they happened",
        handle_incident_closed_early,
    )
    common.add_csv(parser)


def handle_incident_closed_early(ctx: CliContext, args: argparse.Namespace) -> int:
    report = closure_rules.incident_closed_early(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "occurred_on": row.occurred_on.isoformat(),
                "closed_on": row.closed_on.isoformat(),
                "days_backwards": row.days_backwards,
                "severity": row.severity,
            }
            for row in report.rows
        ],
        view_render.incident_closed_early_csv(report)
        if args.csv
        else view_render.incident_closed_early_text(report),
    )
    return 0
