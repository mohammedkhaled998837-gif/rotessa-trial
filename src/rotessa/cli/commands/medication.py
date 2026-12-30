"""Commands for prescriptions and the medication record.

`med due` is the morning check: it lists every dose due today and exits
non-zero when any of them has no answer, so a coordinator sees a gap before an
inspector does.
"""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import medication as med_service
from rotessa.specs.enums import MedOutcome, MedRoute
from rotessa.store import medication as med_store


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    med = subparsers.add_parser("med", help="medication")
    actions = med.add_subparsers(dest="command", required=True)

    add = actions.add_parser("add", help="prescribe a medicine for a client")
    add.add_argument("client", metavar="REF")
    add.add_argument("--name", required=True)
    add.add_argument("--dose", required=True)
    add.add_argument("--route", required=True, type=common.enum_type(MedRoute, "route"))
    add.add_argument(
        "--at", dest="due_minute", required=True, type=common.clock_time, metavar="HH:MM"
    )
    add.add_argument("--from", dest="starts_on", required=True, type=common.iso_date)
    add.add_argument("--to", dest="ends_on", type=common.iso_date)
    add.add_argument("--instructions", default="")
    common.add_write_flags(add)
    add.set_defaults(handler=handle_add)

    listing = actions.add_parser("list", help="a client's medicines")
    listing.add_argument("client", metavar="REF")
    listing.add_argument("--active", action="store_true", help="only what is in force")
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    stop = actions.add_parser("stop", help="stop a medicine from a day")
    stop.add_argument("medication_id")
    stop.add_argument("--on", required=True, type=common.iso_date)
    stop.add_argument("--reason", default="")
    common.add_write_flags(stop)
    stop.set_defaults(handler=handle_stop)

    record = actions.add_parser("record", help="record what happened to one dose")
    record.add_argument("medication_id")
    record.add_argument("--outcome", required=True, type=common.enum_type(MedOutcome, "outcome"))
    record.add_argument("--visit", dest="visit_id", metavar="ID")
    record.add_argument("--on", type=common.iso_date)
    record.add_argument("--note", default="")
    common.add_write_flags(record)
    record.set_defaults(handler=handle_record)

    adherence = actions.add_parser("adherence", help="what happened to every dose in a period")
    adherence.add_argument("--from", dest="start", required=True, type=common.iso_date)
    adherence.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_json(adherence)
    adherence.set_defaults(handler=handle_adherence)

    due = actions.add_parser("due", help="every dose due on a day, and whether it was answered")
    due.add_argument("--on", required=True, type=common.iso_date)
    common.add_json(due)
    due.set_defaults(handler=handle_due)


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    medication = med_service.prescribe(
        ctx.database,
        ctx.clock,
        client_id=common.client_or_refuse(ctx.database, args.client),
        name=args.name,
        dose=args.dose,
        route=args.route,
        due_minute=args.due_minute,
        starts_on=args.starts_on,
        ends_on=args.ends_on,
        instructions=args.instructions,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.medication_payload(medication), render.medications_text([medication]))
    return 0


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    records = med_store.for_client(
        ctx.database, common.client_or_refuse(ctx.database, args.client), active_only=args.active
    )
    ctx.emit(
        [render.medication_payload(record) for record in records],
        render.medications_text(records),
    )
    return 0


def handle_stop(ctx: CliContext, args: argparse.Namespace) -> int:
    medication = med_service.stop(
        ctx.database,
        ctx.clock,
        medication_id=args.medication_id,
        on=args.on,
        reason=args.reason,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.medication_payload(medication), render.medications_text([medication]))
    return 0


def handle_record(ctx: CliContext, args: argparse.Namespace) -> int:
    event = med_service.record(
        ctx.database,
        ctx.clock,
        medication_id=args.medication_id,
        outcome=args.outcome,
        visit_id=args.visit_id,
        on=args.on,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.medication_event_payload(event), render.medication_events_text([event]))
    return 0


def handle_adherence(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = med_service.adherence(ctx.database, start=args.start, end=args.end)
    ctx.emit([render.adherence_payload(row) for row in rows], render.adherence_text(rows))
    return 0


def handle_due(ctx: CliContext, args: argparse.Namespace) -> int:
    doses = med_service.due(ctx.database, on=args.on)
    ctx.emit(
        [render.dose_payload(dose) for dose in doses],
        render.doses_text(doses),
    )
    return 0 if all(dose.recorded for dose in doses) else 1
