"""The handler for the carer documents that have run out."""

from __future__ import annotations

import argparse

from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import credential_lapsed as view_render
from rotessa.domain import credential_lapsed as lapsed_rules


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """Register the credential lapsed report."""
    parser = actions.add_parser(
        "credential-lapsed", help="which carer documents have run out, and by how long"
    )
    parser.add_argument("--as-of", type=common.iso_date)
    common.add_json(parser)
    common.add_csv(parser)
    parser.set_defaults(handler=handle_credential_lapsed)


def handle_credential_lapsed(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    report = lapsed_rules.credential_lapsed(ctx.database, as_of=as_of)
    ctx.emit(
        [
            {
                "carer_reference": row.carer_reference,
                "kind": row.kind,
                "expired_on": row.expired_on.isoformat(),
                "lapsed_days": row.lapsed_days,
            }
            for row in report.rows
        ],
        view_render.credential_lapsed_csv(report)
        if args.csv
        else view_render.credential_lapsed_text(report),
    )
    return 0
