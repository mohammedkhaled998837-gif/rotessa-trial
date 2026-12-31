"""Commands for the credentials a carer holds."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import credentials as credential_service
from rotessa.domain import parties
from rotessa.errors import InputError
from rotessa.specs.enums import CredentialKind


def credential_kind(text: str) -> CredentialKind:
    """Use plain language at the desk and retain the existing storage code."""
    if text.strip().lower().replace("_", "-").replace(" ", "-") == "background-check":
        return CredentialKind.DBS
    try:
        return CredentialKind.parse(text, field="kind")
    except InputError as error:
        raise argparse.ArgumentTypeError(
            error.message.replace("dbs", "background-check")
        ) from error


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    credential = subparsers.add_parser("credential", help="carer clearances")
    actions = credential.add_subparsers(dest="command", required=True)

    record = actions.add_parser("add", help="record a clearance on a carer")
    record.add_argument("carer", metavar="REF")
    record.add_argument(
        "--kind",
        required=True,
        type=credential_kind,
        help="document kind, for example background-check",
    )
    record.add_argument("--issued", dest="issued_on", required=True, type=common.iso_date)
    record.add_argument("--expires", dest="expires_on", type=common.iso_date)
    record.add_argument("--reference", default="", help="certificate or check number")
    record.add_argument("--note", default="")
    common.add_write_flags(record)
    record.set_defaults(handler=handle_add)

    listing = actions.add_parser("list", help="the clearances one carer holds")
    listing.add_argument("carer", metavar="REF")
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    expiring = actions.add_parser("expiring", help="clearances lapsed, missing or about to lapse")
    expiring.add_argument("--on", dest="as_of", type=common.iso_date)
    expiring.add_argument("--within", dest="within_days", type=int, default=30)
    common.add_json(expiring)
    expiring.set_defaults(handler=handle_expiring)


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    credential = credential_service.record(
        ctx.database,
        ctx.clock,
        carer_id=carer.id,
        kind=args.kind,
        issued_on=args.issued_on,
        expires_on=args.expires_on,
        reference=args.reference,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.credential_payload(credential), render.credentials_text([credential]))
    return 0


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    records = credential_service.held_by(ctx.database, carer.id)
    ctx.emit(
        [render.credential_payload(record) for record in records],
        render.credentials_text(records),
    )
    return 0


def handle_expiring(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of if args.as_of is not None else ctx.clock.today()
    rows = credential_service.outstanding(ctx.database, as_of=as_of, within_days=args.within_days)
    ctx.emit([render.outstanding_payload(row) for row in rows], render.outstanding_text(rows))
    return 1 if any(row.state == "expired" for row in rows) else 0
