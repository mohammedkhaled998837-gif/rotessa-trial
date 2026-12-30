"""The handler for how often a client's care is rewritten."""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import plan_churn as view_render
from rotessa.domain import plan_churn as churn_rules


def handle_plan_churn(ctx: CliContext, args: argparse.Namespace) -> int:
    churn = churn_rules.plan_churn(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        {
            "versions": churn.versions,
            "clients": churn.clients,
            "rewrite_bp": churn.rewrite_bp,
            "rewritten": [
                {
                    "client": row.client_reference,
                    "versions": row.versions,
                    "last_started": row.last_starts_on.isoformat(),
                }
                for row in churn.rewritten
            ],
        },
        view_render.plan_churn_csv(churn.rewritten)
        if args.csv
        else view_render.plan_churn_text(churn),
    )
    return 0
