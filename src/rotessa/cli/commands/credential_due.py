"""The handler for the carer documents running out soon."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_due as view_render
from rotessa.domain import credential_due as due_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential due report."""
    parser = actions.add_parser(
        "credential-due", help="which carer documents run out soon, and for whom"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    parser.add_argument("--horizon-days", type=int, default=due_rules.DEFAULT_HORIZON_DAYS)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_credential_due)


def handle_credential_due(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = due_rules.credential_due(ctx.database, as_of=as_of, horizon_days=args.horizon_days)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "expires_on": row.expires_on.isoformat(),
                "days_left": row.days_left,
            }
            for row in report.rows
        ],
        view_render.credential_due_csv(report)
        if args.csv
        else view_render.credential_due_text(report),
    )
    return 0
