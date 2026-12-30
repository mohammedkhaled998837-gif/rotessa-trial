"""Commands for medicine that came back: the trail and the disposal log."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import returns as return_service
from rotessa.specs.enums import ReturnMethod
from rotessa.store.records import MedicineReturn


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    medicine = subparsers.add_parser("medicine", help="returned medicine")
    actions = medicine.add_subparsers(dest="command", required=True)

    record = actions.add_parser("return", help="record stock that came back")
    record.add_argument("client", metavar="REF")
    record.add_argument("--medicine", required=True)
    record.add_argument("--quantity", required=True, type=int)
    record.add_argument("--unit", default="tablets")
    record.add_argument("--on", dest="returned_on", required=True, type=common.iso_date)
    record.add_argument("--reason", required=True)
    record.add_argument("--received-by", dest="received_by", required=True)
    record.add_argument("--method", required=True, type=common.enum_type(ReturnMethod, "method"))
    common.add_write_flags(record)
    record.set_defaults(handler=handle_return)

    listing = actions.add_parser("returns", help="the returns on one client")
    listing.add_argument("client", metavar="REF")
    common.add_json(listing)
    listing.set_defaults(handler=handle_returns)

    log = actions.add_parser("disposal", help="what left the building in a period")
    log.add_argument("--from", dest="start", required=True, type=common.iso_date)
    log.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_json(log)
    log.set_defaults(handler=handle_disposal)


def _emit_one(ctx: CliContext, returned: MedicineReturn) -> int:
    """One return, as JSON or as a table, whichever was asked for."""
    ctx.emit(render.return_payload(returned), render.returns_text([returned]))
    return 0


def handle_return(ctx: CliContext, args: argparse.Namespace) -> int:
    client = common.client_or_refuse(ctx.database, args.client)
    returned = return_service.record(
        ctx.database,
        ctx.clock,
        client_id=client,
        medicine=args.medicine,
        quantity=args.quantity,
        unit=args.unit,
        returned_on=args.returned_on,
        reason=args.reason,
        received_by=args.received_by,
        method=args.method,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, returned)


def handle_returns(ctx: CliContext, args: argparse.Namespace) -> int:
    client = common.client_or_refuse(ctx.database, args.client)
    held = return_service.for_client(ctx.database, client)
    ctx.emit([render.return_payload(row) for row in held], render.returns_text(held))
    return 0


def handle_disposal(ctx: CliContext, args: argparse.Namespace) -> int:
    lines = return_service.disposal_log(ctx.database, start=args.start, end=args.end)
    ctx.emit([render.disposal_payload(line) for line in lines], render.disposal_text(lines))
    return 0
