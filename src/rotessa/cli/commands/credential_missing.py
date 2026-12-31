"""The handler for the carers missing a document of one kind."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.commands.credentials import credential_kind
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_missing as view_render
from rotessa.domain import credential_missing as missing_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential missing report."""
    parser = actions.add_parser(
        "credential-missing", help="which active carers have no document of a kind on record"
    )
    parser.add_argument(
        "--kind",
        type=credential_kind,
        help="document kind, for example background-check",
        required=True,
    )
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_credential_missing)


def handle_credential_missing(ctx: CliContext, args: argparse.Namespace) -> int:
    report = missing_rules.credential_missing(ctx.database, kind=args.kind)
    ctx.emit(
        [{"carer_reference": row.carer_reference} for row in report.rows],
        view_render.credential_missing_csv(report)
        if args.csv
        else view_render.credential_missing_text(report),
    )
    return 0
