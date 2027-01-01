"""The handler for the active clients with no care plan."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import client_no_plan as view_render
from rotessa.domain import client_no_plan as plan_rules


def handle_client_no_plan(ctx: CliContext, args: argparse.Namespace) -> int:
    report = plan_rules.client_no_plan(ctx.database, as_of=args.end)
    ctx.emit(
        [
            {
                "client_reference": row.client_reference,
                "client_name": row.client_name,
                "funder_reference": row.funder_reference,
                "last_visit_on": None
                if row.last_visit_on is None
                else row.last_visit_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.client_no_plan_csv(report)
        if args.csv
        else view_render.client_no_plan_text(report),
    )
    return 0


register = common.report(
    "client-no-plan",
    "which active clients have no care plan",
    handle_client_no_plan,
    dates="window",
)
