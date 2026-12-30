"""Commands for the incident record."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import incidents as incident_service
from rotessa.specs.enums import IncidentCategory, IncidentSeverity
from rotessa.store.records import IncidentAction


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    incident = subparsers.add_parser("incident", help="incidents")
    actions = incident.add_subparsers(dest="command", required=True)

    record = actions.add_parser("report", help="write an incident into the record")
    record.add_argument("client", metavar="REF")
    record.add_argument("--on", dest="occurred_on", required=True, type=common.iso_date)
    record.add_argument(
        "--category", required=True, type=common.enum_type(IncidentCategory, "category")
    )
    record.add_argument(
        "--severity", required=True, type=common.enum_type(IncidentSeverity, "severity")
    )
    record.add_argument("--summary", required=True)
    record.add_argument("--action", dest="action_taken", default="")
    record.add_argument("--visit", dest="visit_id", metavar="ID")
    common.add_write_flags(record)
    record.set_defaults(handler=handle_report)

    act = actions.add_parser("action", help="record what will be done about an incident")
    act.add_argument("incident_id")
    act.add_argument("--text", dest="description", required=True)
    act.add_argument("--owner", required=True)
    act.add_argument("--due", dest="due_on", required=True, type=common.iso_date)
    common.add_write_flags(act)
    act.set_defaults(handler=handle_action)

    done = actions.add_parser("done", help="mark an action done")
    done.add_argument("incident_id")
    done.add_argument("action_id")
    done.add_argument("--on", dest="done_on", type=common.iso_date)
    common.add_write_flags(done)
    done.set_defaults(handler=handle_action_done)

    close = actions.add_parser("close", help="close an incident whose actions are done")
    close.add_argument("incident_id")
    close.add_argument("--note", default="")
    common.add_write_flags(close)
    close.set_defaults(handler=handle_close)

    reopen = actions.add_parser("reopen", help="reopen a closed incident")
    reopen.add_argument("incident_id")
    common.add_write_flags(reopen)
    reopen.set_defaults(handler=handle_reopen)

    show = actions.add_parser("show", help="one incident with its actions")
    show.add_argument("incident_id")
    common.add_json(show)
    show.set_defaults(handler=handle_show)

    listing = actions.add_parser("list", help="incidents in a period")
    listing.add_argument("--from", dest="start", required=True, type=common.iso_date)
    listing.add_argument("--to", dest="end", required=True, type=common.iso_date)
    listing.add_argument("--client", metavar="REF")
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)


def handle_report(ctx: CliContext, args: argparse.Namespace) -> int:
    incident = incident_service.report(
        ctx.database,
        ctx.clock,
        client_id=common.client_or_refuse(ctx.database, args.client),
        category=args.category,
        severity=args.severity,
        summary=args.summary,
        occurred_on=args.occurred_on,
        visit_id=args.visit_id,
        action_taken=args.action_taken,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.incident_payload(incident), render.incidents_text([incident]))
    return 0


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    records = incident_service.for_period(ctx.database, start=args.start, end=args.end)
    if args.client:
        client_id = common.client_or_refuse(ctx.database, args.client)
        records = [row for row in records if row.client_id == client_id]
    ctx.emit(
        [render.incident_payload(record) for record in records],
        render.incidents_text(records),
    )
    return 0


def _emit_action(ctx: CliContext, action: IncidentAction) -> int:
    """One incident action, as JSON or as a table, whichever was asked for."""
    ctx.emit(render.incident_action_payload(action), render.incident_actions_text([action]))
    return 0


def handle_action(ctx: CliContext, args: argparse.Namespace) -> int:
    action = incident_service.add_action(
        ctx.database,
        ctx.clock,
        incident_id=args.incident_id,
        description=args.description,
        owner=args.owner,
        due_on=args.due_on,
        actor=ctx.require_actor(),
    )
    return _emit_action(ctx, action)


def handle_action_done(ctx: CliContext, args: argparse.Namespace) -> int:
    action = incident_service.complete_action(
        ctx.database,
        ctx.clock,
        incident_id=args.incident_id,
        action_id=args.action_id,
        done_on=args.done_on,
        actor=ctx.require_actor(),
    )
    return _emit_action(ctx, action)


def handle_close(ctx: CliContext, args: argparse.Namespace) -> int:
    incident = incident_service.close(
        ctx.database,
        ctx.clock,
        incident_id=args.incident_id,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.incident_payload(incident), render.incidents_text([incident]))
    return 0


def handle_reopen(ctx: CliContext, args: argparse.Namespace) -> int:
    incident = incident_service.reopen(
        ctx.database, ctx.clock, incident_id=args.incident_id, actor=ctx.require_actor()
    )
    ctx.emit(render.incident_payload(incident), render.incidents_text([incident]))
    return 0


def handle_show(ctx: CliContext, args: argparse.Namespace) -> int:
    incident = incident_service.get(ctx.database, args.incident_id)
    held = incident_service.actions(ctx.database, incident.id)
    ctx.emit(
        {
            "incident": render.incident_payload(incident),
            "actions": [render.incident_action_payload(action) for action in held],
        },
        render.incidents_text([incident]) + "\n\n" + render.incident_actions_text(held),
    )
    return 0
