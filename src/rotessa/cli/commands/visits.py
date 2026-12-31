"""Visit commands: the day's list, who can take a visit, and its lifecycle."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.context import CliContext
from rotessa.domain import cover, coverage, reschedule
from rotessa.domain import notes as note_service
from rotessa.domain import publication as publication_service
from rotessa.domain import visits as visit_service
from rotessa.store import carers as carer_store
from rotessa.store import parties as party_store
from rotessa.store import visits as visit_store
from rotessa.store.records import Client, Visit


def handle_day(ctx: CliContext, args: argparse.Namespace) -> int:
    states = None if args.state is None else [args.state]
    records = visit_store.between(ctx.database, start=args.on, end=args.on, states=states)
    rows = _rows(ctx, records)
    ctx.emit(
        [render.day_payload(visit, client, carer) for visit, client, carer in rows],
        render.day_text(rows),
    )
    return 0


def handle_alternatives(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = visit_store.get(ctx.database, args.visit_id)
    rows = cover.alternatives(ctx.database, visit)
    ctx.emit([render.alternative_payload(row) for row in rows], render.alternatives_text(rows))
    return 0 if any(row.can_take for row in rows) else 1


def handle_assign(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = coverage.assign(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        carer_reference=args.carer,
        actor=ctx.require_actor(),
    )
    return _emit_visit(ctx, visit)


def handle_start(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = visit_service.start(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        actor=ctx.require_actor(),
        allow_late=args.late,
        at_minute=args.at,
    )
    return _emit_visit(ctx, visit)


def handle_complete(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = visit_service.complete(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        actor=ctx.require_actor(),
        minutes_delivered=args.minutes,
        note=args.note,
        allow_short=args.allow_short,
        allow_long=args.allow_long,
    )
    return _emit_visit(ctx, visit)


def handle_correct(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = visit_service.correct_minutes(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        actor=ctx.require_actor(),
        minutes=args.minutes,
        reason=args.reason,
    )
    return _emit_visit(ctx, visit)


def handle_miss(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = visit_service.miss(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        actor=ctx.require_actor(),
        reason=args.reason,
    )
    return _emit_visit(ctx, visit)


def handle_move(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = reschedule.move(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        window_start=args.window_start,
        window_end=args.window_end,
        duration_minutes=args.minutes,
        after_publish=args.after_publish,
        actor=ctx.require_actor(),
    )
    return _emit_visit(ctx, visit)


def handle_cancel(ctx: CliContext, args: argparse.Namespace) -> int:
    visit = visit_service.cancel(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        actor=ctx.require_actor(),
        reason=args.reason,
        force=args.force,
        after_publish=args.after_publish,
    )
    return _emit_visit(ctx, visit)


def _emit_visit(ctx: CliContext, visit: Visit) -> int:
    """Print one visit the way every single-visit command prints it."""
    rows = _rows(ctx, [visit])
    visit_row, client_row, carer_row = rows[0]
    ctx.emit([render.day_payload(visit_row, client_row, carer_row)], render.day_text(rows))
    return 0


def _rows(ctx: CliContext, records: list[Visit]) -> list[tuple[Visit, Client, str]]:
    """Pair each visit with the client it is for and the carer on it."""
    rows: list[tuple[Visit, Client, str]] = []
    for visit in records:
        client = party_store.get_client(ctx.database, visit.client_id)
        carer_reference = ""
        if visit.carer_id is not None:
            carer_reference = carer_store.get(ctx.database, visit.carer_id).reference
        rows.append((visit, client, carer_reference))
    return rows


def handle_note(ctx: CliContext, args: argparse.Namespace) -> int:
    note = note_service.add(
        ctx.database,
        ctx.clock,
        visit_id=args.visit_id,
        text=args.text,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.note_payload(note), render.notes_text([note]))
    return 0


def handle_notes(ctx: CliContext, args: argparse.Namespace) -> int:
    notes = note_service.for_visit(ctx.database, args.visit_id)
    ctx.emit([render.note_payload(note) for note in notes], render.notes_text(notes))
    return 0


def handle_publish(ctx: CliContext, args: argparse.Namespace) -> int:
    publication = publication_service.publish(
        ctx.database,
        ctx.clock,
        week_start=args.week_start,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        {
            "week_start": publication.week_start.isoformat(),
            "published_by": publication.published_by,
            "note": publication.note,
        },
        f"the week of {publication.week_start.isoformat()} is published; "
        "changes now need --after-publish",
    )
    return 0
