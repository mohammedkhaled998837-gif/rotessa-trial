"""Commands for the complaint record."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import complaint_reports
from rotessa.domain import complaints as complaint_service
from rotessa.store.records import Complaint


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    complaint = subparsers.add_parser("complaint", help="complaints and their timescales")
    actions = complaint.add_subparsers(dest="command", required=True)

    record = actions.add_parser("add", help="record a complaint on the day it arrived")
    record.add_argument("reference", metavar="REF")
    record.add_argument("--raised-by", dest="raised_by", required=True)
    record.add_argument("--summary", required=True)
    record.add_argument("--received", dest="received_on", required=True, type=common.iso_date)
    record.add_argument("--client", metavar="REF")
    common.add_write_flags(record)
    record.set_defaults(handler=handle_add)

    listing = actions.add_parser("list", help="complaints received in a period")
    listing.add_argument("--from", dest="start", required=True, type=common.iso_date)
    listing.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    acknowledge = actions.add_parser(
        "acknowledge", help="record that the complaint was acknowledged to the person"
    )
    acknowledge.add_argument("complaint_id")
    acknowledge.add_argument("--on", dest="on", type=common.iso_date)
    common.add_write_flags(acknowledge)
    acknowledge.set_defaults(handler=handle_acknowledge)

    respond = actions.add_parser("respond", help="record the answer that went out")
    respond.add_argument("complaint_id")
    respond.add_argument("--outcome", required=True)
    respond.add_argument("--on", dest="on", type=common.iso_date)
    common.add_write_flags(respond)
    respond.set_defaults(handler=handle_respond)

    show = actions.add_parser("show", help="one complaint by reference or id")
    show.add_argument("complaint_id")
    common.add_json(show)
    show.set_defaults(handler=handle_show)

    close = actions.add_parser("close", help="close a complaint that has been answered")
    close.add_argument("complaint_id")
    close.add_argument("--on", dest="on", type=common.iso_date)
    common.add_write_flags(close)
    close.set_defaults(handler=handle_close)


def _emit_one(ctx: CliContext, complaint: Complaint) -> int:
    """Print one complaint the way every command that touches one prints it."""
    ctx.emit(render.complaint_payload(complaint), render.complaints_text([complaint]))
    return 0


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    complaint = complaint_service.record(
        ctx.database,
        ctx.clock,
        reference=args.reference,
        raised_by=args.raised_by,
        summary=args.summary,
        received_on=args.received_on,
        client_id=common.client_or_refuse(ctx.database, args.client) if args.client else None,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, complaint)


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = complaint_reports.for_period(ctx.database, start=args.start, end=args.end)
    ctx.emit([render.complaint_payload(row) for row in rows], render.complaints_text(rows))
    return 0


def handle_acknowledge(ctx: CliContext, args: argparse.Namespace) -> int:
    target = complaint_service.resolve(ctx.database, args.complaint_id)
    complaint = complaint_service.acknowledge(
        ctx.database, ctx.clock, complaint_id=target.id, on=args.on, actor=ctx.require_actor()
    )
    return _emit_one(ctx, complaint)


def handle_respond(ctx: CliContext, args: argparse.Namespace) -> int:
    target = complaint_service.resolve(ctx.database, args.complaint_id)
    complaint = complaint_service.respond(
        ctx.database,
        ctx.clock,
        complaint_id=target.id,
        outcome=args.outcome,
        on=args.on,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, complaint)


def handle_close(ctx: CliContext, args: argparse.Namespace) -> int:
    target = complaint_service.resolve(ctx.database, args.complaint_id)
    complaint = complaint_service.close(
        ctx.database, ctx.clock, complaint_id=target.id, on=args.on, actor=ctx.require_actor()
    )
    return _emit_one(ctx, complaint)


def handle_show(ctx: CliContext, args: argparse.Namespace) -> int:
    complaint = complaint_service.resolve(ctx.database, args.complaint_id)
    return _emit_one(ctx, complaint)
