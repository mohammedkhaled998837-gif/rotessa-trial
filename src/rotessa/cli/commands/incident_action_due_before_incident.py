"""The handler for incident actions due before the incident happened."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_action_due_before_incident as view_render
from rotessa.domain import incident_action_due_before_incident as action_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the incident action due before incident report."""
    parser = common.add_window(
        actions,
        "incident-action-due-before-incident",
        "which incident actions fall due before the incident happened",
        handle_incident_action_due_before_incident,
    )
    common.add_csv(parser)


def handle_incident_action_due_before_incident(ctx: CliContext, args: argparse.Namespace) -> int:
    report = action_rules.incident_action_due_before_incident(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "action_id": row.action_id,
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "occurred_on": row.occurred_on.isoformat(),
                "due_on": row.due_on.isoformat(),
                "owner": row.owner,
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.incident_action_due_before_incident_csv(report)
        if args.csv
        else view_render.incident_action_due_before_incident_text(report),
    )
    return 0
