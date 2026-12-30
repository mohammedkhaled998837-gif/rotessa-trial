"""The handler for the incidents with no visit."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_no_visit as view_render
from rotessa.domain import incident_no_visit as link_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident no visit report."""
    parser = common.add_window(
        actions,
        "incident-no-visit",
        "which incidents are tied to no visit",
        handle_incident_no_visit,
    )
    common.add_csv(parser)


def handle_incident_no_visit(ctx: CliContext, args: argparse.Namespace) -> int:
    report = link_rules.incident_no_visit(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "occurred_on": row.occurred_on.isoformat(),
                "category": row.category,
                "severity": row.severity,
            }
            for row in report.rows
        ],
        view_render.incident_no_visit_csv(report)
        if args.csv
        else view_render.incident_no_visit_text(report),
    )
    return 0
