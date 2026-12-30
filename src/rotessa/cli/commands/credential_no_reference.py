"""The handler for the clearances with no number."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_no_reference as view_render
from rotessa.domain import credential_no_reference as reference_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential no reference report."""
    parser = actions.add_parser("credential-no-reference", help="which clearances carry no number")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_credential_no_reference)


def handle_credential_no_reference(ctx: CliContext, args: argparse.Namespace) -> int:
    report = reference_rules.credential_no_reference(ctx.database)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "carer_name": row.carer_name,
                "kind": row.kind,
                "issued_on": row.issued_on.isoformat(),
            }
            for row in report.rows
        ],
        view_render.credential_no_reference_csv(report)
        if args.csv
        else view_render.credential_no_reference_text(report),
    )
    return 0
