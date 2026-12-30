"""The handler for the incidents nobody has closed."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_open as view_render
from rotessa.domain import incident_open as open_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident open report."""
    parser = actions.add_parser(
        "incident-open", help="which incidents are still open, and how long they have been open"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_incident_open)


def handle_incident_open(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = open_rules.incident_open(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "occurred_on": row.occurred_on.isoformat(),
                "category": row.category,
                "severity": row.severity,
                "open_days": row.open_days,
            }
            for row in report.rows
        ],
        view_render.incident_open_csv(report)
        if args.csv
        else view_render.incident_open_text(report),
    )
    return 0
