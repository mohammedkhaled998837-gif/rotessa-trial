"""The handler for the clearances with no expiry."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_no_expiry as view_render
from rotessa.domain import credential_no_expiry as expiry_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential no expiry report."""
    parser = actions.add_parser(
        "credential-no-expiry", help="which clearances carry no expiry date"
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_credential_no_expiry)


def handle_credential_no_expiry(ctx: CliContext, args: argparse.Namespace) -> int:
    report = expiry_rules.credential_no_expiry(ctx.database)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "kind": row.kind,
                "reference": row.reference,
                "issued_on": row.issued_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.credential_no_expiry_csv(report)
        if args.csv
        else view_render.credential_no_expiry_text(report),
    )
    return 0
