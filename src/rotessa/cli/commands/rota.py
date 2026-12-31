"""Commands for carers, the rota and the visits themselves."""

from __future__ import annotations

import argparse
from datetime import timedelta

from rotessa.cli import render
from rotessa.cli.commands import carers as carer_commands
from rotessa.cli.commands import common
from rotessa.cli.commands.visits import (
    handle_alternatives,
    handle_assign,
    handle_cancel,
    handle_complete,
    handle_correct,
    handle_day,
    handle_miss,
    handle_move,
    handle_note,
    handle_notes,
    handle_publish,
    handle_start,
)
from rotessa.cli.context import CliContext
from rotessa.domain import cover, roster
from rotessa.domain import gaps as gaps_report
from rotessa.specs.enums import VisitState
from rotessa.store.settings import int_setting


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """The three groups this area owns, each registered on its own."""
    carer_commands.register_carers(subparsers)
    register_rota(subparsers)
    register_visits(subparsers)


def register_rota(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """The week: generate the visits, find the gaps, cover them, publish."""
    rota = subparsers.add_parser("rota", help="generate and cover the rota")
    rota_actions = rota.add_subparsers(dest="command", required=True)
    generate = rota_actions.add_parser("generate", help="create visits from a care plan")
    generate.add_argument("client", metavar="REF")
    generate.add_argument("--from", dest="start", required=True, type=common.iso_date)
    generate.add_argument(
        "--to", dest="end", type=common.iso_date, help="default: the configured rota period"
    )
    common.add_write_flags(generate)
    generate.set_defaults(handler=handle_generate)
    gaps = rota_actions.add_parser("gaps", help="unassigned visits and why")
    gaps.add_argument("--from", dest="start", required=True, type=common.iso_date)
    gaps.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_json(gaps)
    gaps.set_defaults(handler=handle_gaps)
    propose = rota_actions.add_parser("propose", help="what cover would do, without doing it")
    propose.add_argument("--from", dest="start", required=True, type=common.iso_date)
    propose.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_json(propose)
    propose.set_defaults(handler=handle_propose)
    cover = rota_actions.add_parser("cover", help="assign carers to unassigned visits")
    cover.add_argument("--from", dest="start", required=True, type=common.iso_date)
    cover.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_write_flags(cover)
    cover.set_defaults(handler=handle_cover)
    publish = rota_actions.add_parser("publish", help="hand a week of rota to the carers")
    publish.add_argument("--week", dest="week_start", required=True, type=common.iso_date)
    publish.add_argument("--note", default="")
    common.add_write_flags(publish)
    publish.set_defaults(handler=handle_publish)


def register_visits(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """One visit: the day list, who can take it, and the visit own states."""
    visit = subparsers.add_parser("visit", help="visits")
    visit_actions = visit.add_subparsers(dest="command", required=True)
    day = visit_actions.add_parser("day", help="the visits on one date")
    day.add_argument("--on", type=common.iso_date, required=True)
    day.add_argument("--state", type=common.enum_type(VisitState, "state"))
    common.add_json(day)
    day.set_defaults(handler=handle_day)
    options = visit_actions.add_parser("alternatives", help="who can take this visit, and why not")
    options.add_argument("visit_id")
    common.add_json(options)
    options.set_defaults(handler=handle_alternatives)
    assign = visit_actions.add_parser("assign", help="put a named carer on a visit")
    assign.add_argument("visit_id")
    assign.add_argument("--carer", required=True, metavar="REF")
    common.add_write_flags(assign)
    assign.set_defaults(handler=handle_assign)
    start = visit_actions.add_parser("start", help="mark a visit as under way")
    start.add_argument("visit_id")
    start.add_argument(
        "--late",
        action="store_true",
        help="start a visit whose window closed longer ago than the grace window",
    )
    start.add_argument(
        "--at",
        type=common.clock_time,
        metavar="HH:MM",
        help="when the care began on the visit's own day, for a visit written up later",
    )
    common.add_write_flags(start)
    start.set_defaults(handler=handle_start)
    complete = visit_actions.add_parser("complete", help="close a visit")
    complete.add_argument("visit_id")
    complete.add_argument("--minutes", type=int, help="minutes actually delivered")
    complete.add_argument("--note")
    complete.add_argument(
        "--allow-short",
        action="store_true",
        help="close a materially short visit without saying why",
    )
    complete.add_argument(
        "--allow-long",
        action="store_true",
        help="close a visit that ran materially longer than booked without saying why",
    )
    common.add_write_flags(complete)
    complete.set_defaults(handler=handle_complete)
    correct = visit_actions.add_parser(
        "correct", help="correct a completed visit's delivered minutes"
    )
    correct.add_argument("visit_id")
    correct.add_argument("--minutes", required=True, type=int)
    correct.add_argument("--reason", required=True)
    common.add_write_flags(correct)
    correct.set_defaults(handler=handle_correct)
    miss = visit_actions.add_parser("miss", help="record that a visit did not happen")
    miss.add_argument("visit_id")
    miss.add_argument("--reason", required=True)
    common.add_write_flags(miss)
    miss.set_defaults(handler=handle_miss)
    move = visit_actions.add_parser("move", help="move a visit to another time")
    move.add_argument("visit_id")
    move.add_argument("--from", dest="window_start", required=True, type=common.clock_time)
    move.add_argument("--to", dest="window_end", required=True, type=common.clock_time)
    move.add_argument("--minutes", type=int, help="new duration, if it changes")
    move.add_argument(
        "--after-publish", action="store_true", help="the carer has been told about the change"
    )
    common.add_write_flags(move)
    move.set_defaults(handler=handle_move)
    cancel = visit_actions.add_parser("cancel", help="call a visit off")
    cancel.add_argument("visit_id")
    cancel.add_argument("--reason", required=True)
    cancel.add_argument("--force", action="store_true", help="cancel inside the notice window")
    cancel.add_argument(
        "--after-publish", action="store_true", help="the carer has been told about the change"
    )
    common.add_write_flags(cancel)
    cancel.set_defaults(handler=handle_cancel)
    note = visit_actions.add_parser("note", help="write a note about a visit")
    note.add_argument("visit_id")
    note.add_argument("--text", required=True)
    common.add_write_flags(note)
    note.set_defaults(handler=handle_note)
    notes = visit_actions.add_parser("notes", help="the notes on a visit")
    notes.add_argument("visit_id")
    common.add_json(notes)
    notes.set_defaults(handler=handle_notes)


def handle_generate(ctx: CliContext, args: argparse.Namespace) -> int:
    end = args.end or args.start + timedelta(days=int_setting(ctx.database, "rota.period_days") - 1)
    result = roster.generate(
        ctx.database,
        ctx.clock,
        client_reference=args.client,
        start=args.start,
        end=end,
        actor=ctx.require_actor(),
    )
    payload = {
        "created": len(result.created),
        "already_present": result.already_present,
        "outside_plan": result.outside_plan,
        "paused": result.paused,
        "after_contract": result.after_contract,
    }
    ctx.emit(
        payload,
        f"created {len(result.created)} visits; {result.already_present} already there; "
        f"{result.outside_plan} outside the plan dates; {result.paused} in a paused stretch; "
        f"{result.after_contract} after the contract ended",
    )
    return 0


def handle_propose(ctx: CliContext, args: argparse.Namespace) -> int:
    proposals = cover.propose(ctx.database, start=args.start, end=args.end)
    ctx.emit([render.proposal_payload(row) for row in proposals], render.proposals_text(proposals))
    return 0 if all(row.carer_reference for row in proposals) else 1


def handle_cover(ctx: CliContext, args: argparse.Namespace) -> int:
    result = cover.cover(
        ctx.database,
        ctx.clock,
        start=args.start,
        end=args.end,
        actor=ctx.require_actor(),
    )
    rows = [[visit_id, carer_reference] for visit_id, carer_reference in result.assigned]
    text = render.table(["Visit", "Carer"], rows) if rows else "No visits needed covering."
    if result.uncovered:
        text += "\n\nUncovered:\n" + "\n".join(
            f"  {visit_id}  {day}  {reason}" for visit_id, day, reason in result.uncovered
        )
    ctx.emit(
        {
            "assigned": len(result.assigned),
            "uncovered": [
                {"visit_id": visit_id, "date": day, "reason": reason}
                for visit_id, day, reason in result.uncovered
            ],
        },
        text,
    )
    return 0 if not result.uncovered else 1


def handle_gaps(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = gaps_report.unassigned(ctx.database, start=args.start, end=args.end)
    text = render.table(
        ["Date", "Window", "Client", "Task", "Reason"],
        [
            [
                row.visit_date.isoformat(),
                row.window,
                row.client_reference,
                row.task,
                row.reason,
            ]
            for row in rows
        ]
        or [["(none)", "", "", "", "every visit has a carer"]],
    )
    ctx.emit([render.gap_payload(row) for row in rows], text)
    return 0 if not rows else 1
