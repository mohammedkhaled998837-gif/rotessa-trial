"""The handler for the incidents with nothing promised."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_no_action as view_render
from rotessa.domain import incident_no_action as bare_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident no action report."""
    parser = common.add_window(
        actions,
        "incident-no-action",
        "which incidents carry no action at all",
        handle_incident_no_action,
    )
    common.add_csv(parser)


def handle_incident_no_action(ctx: CliContext, args: argparse.Namespace) -> int:
    report = bare_rules.incident_no_action(ctx.database, start=args.start, end=args.end)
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
        view_render.incident_no_action_csv(report)
        if args.csv
        else view_render.incident_no_action_text(report),
    )
    return 0
