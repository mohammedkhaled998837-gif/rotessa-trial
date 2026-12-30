"""Commands for the supervision record."""

from __future__ import annotations

import argparse
from datetime import date

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import parties
from rotessa.domain import supervision as supervision_service
from rotessa.specs.enums import SupervisionKind
from rotessa.store.records import Supervision


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    supervision = subparsers.add_parser("supervision", help="carer supervision")
    actions = supervision.add_subparsers(dest="command", required=True)

    record = actions.add_parser("add", help="record a supervision that was held")
    record.add_argument("carer", metavar="REF")
    record.add_argument("--kind", required=True, type=common.enum_type(SupervisionKind, "kind"))
    record.add_argument("--held", dest="held_on", required=True, type=common.iso_date)
    record.add_argument("--supervisor", required=True)
    record.add_argument("--next", dest="next_due_on", type=common.iso_date)
    record.add_argument("--notes", default="")
    common.add_write_flags(record)
    record.set_defaults(handler=handle_add)

    listing = actions.add_parser("list", help="the supervisions on one carer")
    listing.add_argument("carer", metavar="REF")
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    due = actions.add_parser("due", help="what is missing, overdue or falling due")
    due.add_argument("--as-of", dest="as_of", type=common.iso_date)
    due.add_argument("--within", dest="within_days", type=int, default=14)
    common.add_json(due)
    due.set_defaults(handler=handle_due)


def _emit_one(ctx: CliContext, supervision: Supervision) -> int:
    ctx.emit(render.supervision_payload(supervision), render.supervisions_text([supervision]))
    return 0


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    supervision = supervision_service.record(
        ctx.database,
        ctx.clock,
        carer_id=carer.id,
        kind=args.kind,
        held_on=args.held_on,
        supervisor=args.supervisor,
        next_due_on=args.next_due_on,
        notes=args.notes,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, supervision)


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    held = supervision_service.held_by(ctx.database, carer.id)
    ctx.emit([render.supervision_payload(row) for row in held], render.supervisions_text(held))
    return 0


def report_due(ctx: CliContext, *, as_of: date | None, within_days: int) -> int:
    """What is missing, overdue or falling due, and whether anything is late.

    Two commands ask this question: ``supervision due`` for the supervisor and
    ``report supervision`` for the manager reading the whole desk. They answer
    with the same rows and the same exit code, so the answer is computed once.
    """
    day = as_of if as_of is not None else ctx.clock.today()
    rows = supervision_service.needs_attention(ctx.database, as_of=day, within_days=within_days)
    ctx.emit(
        [render.supervision_state_payload(row) for row in rows],
        render.supervision_states_text(rows),
    )
    return 1 if any(row.state in ("missing", "overdue") for row in rows) else 0


def handle_due(ctx: CliContext, args: argparse.Namespace) -> int:
    return report_due(ctx, as_of=args.as_of, within_days=args.within_days)
