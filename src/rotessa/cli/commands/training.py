"""Commands for the training matrix: what a carer holds and when it lapses."""

from __future__ import annotations

import argparse
from datetime import date

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import parties
from rotessa.domain import training as training_service
from rotessa.specs.enums import CarerStatus, TrainingCourse
from rotessa.store import carers as carer_store
from rotessa.store import trainings as training_store
from rotessa.store.records import Training


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    training = subparsers.add_parser("training", help="carer training and the matrix")
    actions = training.add_subparsers(dest="command", required=True)

    record = actions.add_parser("add", help="record a course a carer has completed")
    record.add_argument("carer", metavar="REF")
    record.add_argument("--course", required=True, type=common.enum_type(TrainingCourse, "course"))
    record.add_argument("--completed", dest="completed_on", required=True, type=common.iso_date)
    record.add_argument("--expires", dest="expires_on", type=common.iso_date)
    record.add_argument("--provider", default="")
    record.add_argument("--reference", default="")
    common.add_write_flags(record)
    record.set_defaults(handler=handle_add)

    listing = actions.add_parser("list", help="the courses on one carer")
    listing.add_argument("carer", metavar="REF")
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    matrix = actions.add_parser("matrix", help="every carer against every mandatory course")
    matrix.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(matrix)
    matrix.set_defaults(handler=handle_matrix)

    renewals = actions.add_parser("renewals", help="certificates lapsing inside a window")
    renewals.add_argument("--as-of", dest="as_of", type=common.iso_date)
    renewals.add_argument("--within", dest="within_days", type=int, default=60)
    common.add_json(renewals)
    renewals.set_defaults(handler=handle_renewals)


def _emit_one(ctx: CliContext, training: Training) -> int:
    ctx.emit(render.training_payload(training), render.trainings_text([training]))
    return 0


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    training = training_service.record(
        ctx.database,
        ctx.clock,
        carer_id=carer.id,
        course=args.course,
        completed_on=args.completed_on,
        expires_on=args.expires_on,
        provider=args.provider,
        reference=args.reference,
        actor=ctx.require_actor(),
    )
    return _emit_one(ctx, training)


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.carer)
    held = training_service.for_carer(ctx.database, carer.id)
    ctx.emit([render.training_payload(row) for row in held], render.trainings_text(held))
    return 0


def report_matrix(ctx: CliContext, *, as_of: date | None) -> int:
    """The gaps an inspection marks, and whether there are any.

    ``training matrix`` shows every cell; ``report training`` shows only the ones
    that are missing or lapsed, which is the list a manager works from. Both ask
    the same question of the same rows, so they answer with one function.
    """
    day = as_of if as_of is not None else ctx.clock.today()
    rows = training_service.gaps(ctx.database, as_of=day)
    ctx.emit(
        [render.training_state_payload(row) for row in rows],
        render.training_states_text(rows),
    )
    return 1 if rows else 0


def handle_matrix(ctx: CliContext, args: argparse.Namespace) -> int:
    day = args.as_of if args.as_of is not None else ctx.clock.today()
    rows = training_service.matrix(ctx.database, as_of=day)
    ctx.emit(
        [render.training_state_payload(row) for row in rows],
        render.training_states_text(rows),
    )
    return 0


def handle_renewals(ctx: CliContext, args: argparse.Namespace) -> int:
    day = args.as_of if args.as_of is not None else ctx.clock.today()
    horizon = day.toordinal() + args.within_days
    rows: list[tuple[str, str, str, str]] = []
    for carer in carer_store.list_carers(ctx.database, status=CarerStatus.ACTIVE):
        for training in training_store.latest_per_course(ctx.database, carer.id).values():
            expires = training.expires_on
            if expires is None or expires.toordinal() > horizon:
                continue
            if training_service.next_renewal(ctx.database, carer.id, as_of=day) is None:
                continue
            rows.append((carer.reference, carer.name, str(training.course), expires.isoformat()))
    rows.sort(key=lambda row: (row[3], row[0], row[2]))
    ctx.emit([render.renewals_payload(row) for row in rows], render.renewals_text(rows))
    return 0
