"""Commands for a client's record: who they are, how a carer gets in, who to ring."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import contacts, parties, status
from rotessa.domain import pauses as pause_service
from rotessa.domain import peep as peep_service
from rotessa.errors import InputError
from rotessa.specs.enums import ClientStatus
from rotessa.store import parties as party_store
from rotessa.store.records import Client


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    client = subparsers.add_parser("client", help="clients")
    client_actions = client.add_subparsers(dest="command", required=True)
    client_add = client_actions.add_parser("add", help="register a client")
    client_add.add_argument("--name", required=True)
    client_add.add_argument("--funder", required=True, metavar="REF")
    client_add.add_argument("--address")
    client_add.add_argument("--city")
    client_add.add_argument("--postcode")
    client_add.add_argument("--telephone")
    client_add.add_argument("--risk", default="", help="comma-separated risk flags")
    common.add_write_flags(client_add)
    client_add.set_defaults(handler=handle_client_add)
    client_list = client_actions.add_parser("list", help="list clients")
    client_list.add_argument("--funder", metavar="REF")
    client_list.add_argument("--status", choices=[str(s) for s in ClientStatus])
    client_list.add_argument("--search")
    client_list.add_argument("--limit", type=int, default=100)
    common.add_json(client_list)
    client_list.set_defaults(handler=handle_client_list)
    client_show = client_actions.add_parser("show", help="show one client")
    client_show.add_argument("reference")
    common.add_json(client_show)
    client_show.set_defaults(handler=handle_client_show)
    client_status = client_actions.add_parser("status", help="suspend, activate or close a client")
    client_status.add_argument("reference")
    client_status.add_argument("--status", required=True, choices=[str(s) for s in ClientStatus])
    client_status.add_argument(
        "--reason",
        default="",
        help="what happened; needed to suspend or close the care",
    )
    client_status.add_argument(
        "--release-visits",
        action="store_true",
        help="close even though visits are still on the books",
    )
    common.add_write_flags(client_status)
    client_status.set_defaults(handler=handle_client_status)

    client_access = client_actions.add_parser("access", help="how a carer gets in")
    client_access.add_argument("reference")
    client_access.add_argument("--notes", dest="access_notes", required=True)
    client_access.add_argument("--pets", default="")
    common.add_write_flags(client_access)
    client_access.set_defaults(handler=handle_client_access)

    client_contact = client_actions.add_parser("contact", help="add someone to ring about a client")
    client_contact.add_argument("reference")
    client_contact.add_argument("--name", required=True)
    client_contact.add_argument("--phone", dest="telephone", required=True)
    client_contact.add_argument("--relationship", default="")
    client_contact.add_argument("--emergency", action="store_true")
    client_contact.add_argument("--note", default="")
    common.add_write_flags(client_contact)
    client_contact.set_defaults(handler=handle_client_contact)
    client_contacts = client_actions.add_parser("contacts", help="the people to ring")
    client_contacts.add_argument("reference")
    common.add_json(client_contacts)
    client_contacts.set_defaults(handler=handle_client_contacts)

    client_peep = client_actions.add_parser("peep", help="the client's emergency evacuation plan")
    client_peep.add_argument("reference")
    client_peep.add_argument("--exits", required=True, help="the ways out, in words a carer reads")
    client_peep.add_argument("--key", dest="key_access", default="", help="where the key is")
    client_peep.add_argument("--lives-alone", dest="lives_alone", action="store_true")
    client_peep.add_argument("--contact-name", dest="contact_name", default="")
    client_peep.add_argument("--contact-phone", dest="contact_phone", default="")
    client_peep.add_argument("--mobility", dest="mobility_needs", default="")
    client_peep.add_argument("--reviewed", dest="reviewed_on", type=common.iso_date)
    common.add_write_flags(client_peep)
    client_peep.set_defaults(handler=handle_client_peep)

    client_pause = client_actions.add_parser("pause", help="suspend care for a stretch of days")
    client_pause.add_argument("reference")
    client_pause.add_argument("--from", dest="starts_on", required=True, type=common.iso_date)
    client_pause.add_argument("--to", dest="ends_on", required=True, type=common.iso_date)
    client_pause.add_argument("--reason", required=True)
    client_pause.add_argument(
        "--release",
        action="store_true",
        help="return visits already booked in that period to the unassigned pool",
    )
    common.add_write_flags(client_pause)
    client_pause.set_defaults(handler=handle_client_pause)
    client_pauses = client_actions.add_parser("pauses", help="the pauses on one client")
    client_pauses.add_argument("reference")
    common.add_json(client_pauses)
    client_pauses.set_defaults(handler=handle_client_pauses)


def handle_client_add(ctx: CliContext, args: argparse.Namespace) -> int:
    client = parties.create_client(
        ctx.database,
        ctx.clock,
        name=args.name,
        funder_reference=args.funder,
        actor=ctx.require_actor(),
        address_line1=args.address,
        city=args.city,
        postcode=args.postcode,
        telephone=args.telephone,
        risk_flags=args.risk,
    )
    ctx.emit(render.client_payload(client), render.clients_text([client]))
    return 0


def handle_client_list(ctx: CliContext, args: argparse.Namespace) -> int:
    funder_id = None
    if args.funder:
        funder = party_store.find_funder_any(ctx.database, args.funder)
        if funder is None:
            raise InputError(
                "no funder with that reference or id", context={"reference": args.funder}
            )
        funder_id = funder.id
    status = None if args.status is None else ClientStatus.parse(args.status, field="status")
    records = party_store.list_clients(
        ctx.database, funder_id=funder_id, status=status, search=args.search, limit=args.limit
    )
    ctx.emit([render.client_payload(record) for record in records], render.clients_text(records))
    return 0


def handle_client_show(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    peep = peep_service.for_client(ctx.database, client.id)
    payload = render.client_payload(client)
    payload["peep"] = None if peep is None else render.peep_payload(peep)
    text = render.clients_text([client])
    if peep is not None:
        text = f"{text}\n\n{render.peep_text(peep, client.reference)}"
    ctx.emit(payload, text)
    return 0


def handle_client_peep(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    reviewed_on = args.reviewed_on if args.reviewed_on is not None else ctx.clock.today()
    peep = peep_service.record(
        ctx.database,
        ctx.clock,
        client_id=client.id,
        exits=args.exits,
        key_access=args.key_access,
        lives_alone=args.lives_alone,
        contact_name=args.contact_name,
        contact_phone=args.contact_phone,
        mobility_needs=args.mobility_needs,
        reviewed_on=reviewed_on,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.peep_payload(peep), render.peep_text(peep, client.reference))
    return 0


def handle_client_status(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    updated = status.set_client_status(
        ctx.database,
        ctx.clock,
        client_id=client.id,
        status=ClientStatus.parse(args.status, field="status"),
        release_visits=args.release_visits,
        actor=ctx.require_actor(),
        reason=args.reason,
    )
    ctx.emit(render.client_payload(updated), render.clients_text([updated]))
    return 0


def handle_client_access(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    updated = status.set_access(
        ctx.database,
        ctx.clock,
        client_id=client.id,
        access_notes=args.access_notes,
        pets=args.pets,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.client_payload(updated), render.clients_text([updated]))
    return 0


def handle_client_contact(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    contact = contacts.add_contact(
        ctx.database,
        ctx.clock,
        client_id=client.id,
        name=args.name,
        telephone=args.telephone,
        relationship=args.relationship,
        is_emergency=args.emergency,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.contact_payload(contact), render.contacts_text(client.reference, [contact]))
    return 0


def handle_client_contacts(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    held = contacts.contacts(ctx.database, client.id)
    ctx.emit(
        [render.contact_payload(contact) for contact in held],
        render.contacts_text(client.reference, held),
    )
    return 0


def handle_client_pause(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    recorded = pause_service.pause(
        ctx.database,
        ctx.clock,
        client_id=client.id,
        starts_on=args.starts_on,
        ends_on=args.ends_on,
        reason=args.reason,
        actor=ctx.require_actor(),
        release_visits=args.release,
    )
    payload = {
        "client": client.reference,
        "from": recorded.starts_on.isoformat(),
        "to": recorded.ends_on.isoformat(),
        "reason": recorded.reason,
    }
    ctx.emit(
        payload,
        f"{client.reference} paused {recorded.starts_on.isoformat()} to "
        f"{recorded.ends_on.isoformat()}: {recorded.reason}",
    )
    return 0


def handle_client_pauses(ctx: CliContext, args: argparse.Namespace) -> int:
    client = require_client(ctx, args.reference)
    held = pause_service.pauses(ctx.database, client.id)
    payload = [
        {
            "client": client.reference,
            "from": pause.starts_on.isoformat(),
            "to": pause.ends_on.isoformat(),
            "reason": pause.reason,
        }
        for pause in held
    ]
    ctx.emit(payload, render.pauses_text(client.reference, held))
    return 0


def require_client(ctx: CliContext, reference: str) -> Client:
    return party_store.get_client(ctx.database, common.client_or_refuse(ctx.database, reference))
