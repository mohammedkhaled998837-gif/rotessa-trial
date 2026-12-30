"""The handler for which clients incidents happen to."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_clients as view_render
from rotessa.domain import incident_clients as client_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident clients report."""
    parser = common.add_window(
        actions, "incident-clients", "which clients incidents happen to", handle_incident_clients
    )
    common.add_csv(parser)


def handle_incident_clients(ctx: CliContext, args: argparse.Namespace) -> int:
    report = client_rules.incident_clients(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "client": row.client_reference,
                "name": row.client_name,
                "incidents": row.incidents,
                "serious": row.serious,
                "last_on": row.last_on.isoformat(),
            }
            for row in report.clients
        ],
        view_render.incident_clients_csv(report)
        if args.csv
        else view_render.incident_clients_text(report),
    )
    return 0
