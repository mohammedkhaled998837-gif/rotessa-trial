"""The handler for the active carers with no credential."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_none as view_render
from rotessa.domain import credential_none as clearance_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential none report."""
    parser = actions.add_parser("credential-none", help="which active carers hold no credential")
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_credential_none)


def handle_credential_none(ctx: CliContext, args: argparse.Namespace) -> int:
    report = clearance_rules.credential_none(ctx.database)
    ctx.emit(
        [
            {"carer_reference": row.carer_reference, "carer_name": row.carer_name}
            for row in report.rows
        ],
        view_render.credential_none_csv(report)
        if args.csv
        else view_render.credential_none_text(report),
    )
    return 0
