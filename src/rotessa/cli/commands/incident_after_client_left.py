"""The handler for the incidents recorded after a client left."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_after_client_left as view_render
from rotessa.domain import incident_after_client_left as left_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident after client left report."""
    parser = common.add_window(
        actions,
        "incident-after-client-left",
        "which incidents belong to a client whose care has ended",
        handle_incident_after_client_left,
    )
    common.add_csv(parser)


def handle_incident_after_client_left(ctx: CliContext, args: argparse.Namespace) -> int:
    report = left_rules.incident_after_client_left(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "client_status": row.client_status,
                "occurred_on": row.occurred_on.isoformat(),
                "category": row.category,
                "severity": row.severity,
                "state": row.state,
            }
            for row in report.rows
        ],
        view_render.incident_after_client_left_csv(report)
        if args.csv
        else view_render.incident_after_client_left_text(report),
    )
    return 0
