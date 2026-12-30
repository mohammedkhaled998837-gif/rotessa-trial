"""Commands for a carer's absence and the return-to-work conversation."""

from __future__ import annotations

import argparse
from datetime import date

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import absence as absence_service
from rotessa.domain import parties
from rotessa.specs.enums import AbsenceKind
from rotessa.store.records import Absence


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    absence = subparsers.add_parser("absence", help="carer sickness and absence")
    actions = absence.add_subparsers(dest="command", required=True)

    record = actions.add_parser("add", help="record a carer's absence")
    record.add_argument("carer", metavar="REF")
    record.add_argument("--kind", required=True, type=common.enum_type(AbsenceKind, "kind"))
    record.add_argument("--from", dest="starts_on", required=True, type=common.iso_date)
    record.add_argument("--to", dest="ends_on", type=common.iso_date)
    record.add_argument("--reason", default="")
    common.add_write_flags(record)
    record.set_defaults(handler=handle_add)

    close = actions.add_parser("close", help="close an absence and record the return to work")
    close.add_argument("absence", metavar="ID")
    close.add_argument("--on", dest="ended_on", required=True, type=common.iso_date)
    close.add_argument("--interviewed-on", dest="interviewed_on", type=common.iso_date)
    close.add_argument("--interviewed-by", dest="interviewed_by", default="")
    close.add_argument("--notes", default="")
    common.add_write_flags(close)
    close.set_defaults(handler=handle_close)

    interview = actions.add_parser(
        "interview", help="record the return-to-work conversation on a closed absence"
    )
    interview.add_argument("absence", metavar="ID")
    interview.add_argument("--on", dest="interviewed_on", required=True, type=common.iso_date)
    interview.add_argument("--by", dest="interviewed_by", required=True)
    interview.add_argument("--notes", default="")
    common.add_write_flags(interview)
    interview.set_defaults(handler=handle_interview)

    listing = actions.add_parser("list", help="the absences on one carer")
    listing.add_argument("carer", metavar="REF")
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    due = actions.add_parser("due", help="who is away, and what waits on an interview")
    due.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(due)
    due.set_defaults(handler=handle_due)


def _emit_one(ctx: CliContext, absence: Absence) -> int:
    """One absence, as JSON or as a table, whichever was asked for."""
    ctx.emit(render.absence_payload(absence), render.absences_text([absence]))
    return 0


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    absence = absence_service.record(
        ctx.database,
        ctx.clock,
        carer_id=carer.id,
        kind=args.kind,
        starts_on=args.starts_on,
        ends_on=args.ends_on,
        reason=args.reason,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, absence)


def handle_close(ctx: CliContext, args: argparse.Namespace) -> int:
    absence = absence_service.close(
        ctx.database,
        ctx.clock,
        absence_id=args.absence,
        ended_on=args.ended_on,
        interviewed_on=args.interviewed_on,
        interviewed_by=args.interviewed_by,
        notes=args.notes,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, absence)


def handle_interview(ctx: CliContext, args: argparse.Namespace) -> int:
    absence = absence_service.interview(
        ctx.database,
        ctx.clock,
        absence_id=args.absence,
        interviewed_on=args.interviewed_on,
        interviewed_by=args.interviewed_by,
        notes=args.notes,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, absence)


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    held = absence_service.for_carer(ctx.database, carer.id)
    ctx.emit([render.absence_payload(row) for row in held], render.absences_text(held))
    return 0


def report_due(ctx: CliContext, *, as_of: date | None) -> int:
    """Who is away, whose absence still owes an interview, and who is off often.

    ``absence due`` and ``report absence`` ask the same question of the same
    rows, so they answer with one function and one exit code.
    """
    day = as_of if as_of is not None else ctx.clock.today()
    rows = absence_service.outstanding(ctx.database, as_of=day)
    ctx.emit(
        [render.absence_state_payload(row) for row in rows],
        render.absence_states_text(rows),
    )
    return 1 if any(row.state == "interview_due" for row in rows) else 0


def handle_due(ctx: CliContext, args: argparse.Namespace) -> int:
    return report_due(ctx, as_of=args.as_of)
