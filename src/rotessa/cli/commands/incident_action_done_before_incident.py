"""The handler for incident actions marked done before the incident."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import incident_action_done_before_incident as view_render
from rotessa.domain import incident_action_done_before_incident as action_rules


def handle_incident_action_done_before_incident(ctx: CliContext, args: argparse.Namespace) -> int:
    report = action_rules.incident_action_done_before_incident(
        ctx.database, start=args.start, end=args.end
    )
    ctx.emit(
        [
            {
                "action_id": row.action_id,
                "incident_id": row.incident_id,
                "client_reference": row.client_reference,
                "occurred_on": row.occurred_on.isoformat(),
                "done_on": row.done_on.isoformat(),
                "owner": row.owner,
                "days_early": row.days_early,
            }
            for row in report.rows
        ],
        view_render.incident_action_done_before_incident_csv(report)
        if args.csv
        else view_render.incident_action_done_before_incident_text(report),
    )
    return 0


register = common.report(
    "incident-action-done-before-incident",
    "which incident actions were marked done before the incident",
    handle_incident_action_done_before_incident,
    dates="window",
)
