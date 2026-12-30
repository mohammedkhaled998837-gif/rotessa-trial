"""Carer commands: registering a carer, their rate, skills and leave."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import carers, parties, payroll
from rotessa.specs.enums import CarerStatus, EmploymentType
from rotessa.store import carers as carer_store
from rotessa.store import rates as rate_store
from rotessa.store.records import Carer


def _carer(ctx: CliContext, reference: str) -> Carer:
    return parties.require_carer(ctx.database, reference)


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = carers.register_carer(
        ctx.database,
        ctx.clock,
        name=args.name,
        contracted_minutes_per_week=args.contract,
        pay_rate_cents=args.pay,
        actor=ctx.require_actor(),
        employment_type=args.type,
        skills=args.skill or [],
    )
    skills = carer_store.skills_for(ctx.database, carer.id)
    ctx.emit(render.carer_payload(carer, skills), render.carers_text([carer]))
    return 0


def handle_carer_rate(ctx: CliContext, args: argparse.Namespace) -> int:
    rate = payroll.schedule_rate(
        ctx.database,
        ctx.clock,
        carer_reference=args.reference,
        effective_from=args.start,
        pay_rate_cents=args.rate,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.carer_rate_payload(rate), render.carer_rates_text([rate]))
    return 0


def handle_carer_rates(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = parties.require_carer(ctx.database, args.reference)
    rows = rate_store.schedule_for(
        ctx.database, rate_store.CARER_SCHEDULE, carer.id, rate_store.carer_rate
    )
    ctx.emit([render.carer_rate_payload(row) for row in rows], render.carer_rates_text(rows))
    return 0


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    records = carer_store.list_carers(ctx.database, status=args.status, limit=args.limit)
    ctx.emit([render.carer_payload(record, []) for record in records], render.carers_text(records))
    return 0


def handle_skill(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = _carer(ctx, args.reference)
    carers.add_carer_skill(
        ctx.database, ctx.clock, carer_id=carer.id, skill=args.skill, actor=ctx.require_actor()
    )
    skills = carer_store.skills_for(ctx.database, carer.id)
    ctx.emit(render.carer_payload(carer, skills), f"{carer.reference}: {', '.join(skills)}")
    return 0


def handle_pattern(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = _carer(ctx, args.reference)
    result = carers.add_pattern(
        ctx.database,
        ctx.clock,
        carer_id=carer.id,
        weekday=args.weekday,
        note=args.note,
        actor=ctx.require_actor(),
        release_visits=args.release,
    )
    pattern = result.pattern
    released = f", {result.affected} visit(s) back in the pool" if result.affected else ""
    ctx.emit(
        {
            "carer": carer.reference,
            "weekday": carers.WEEKDAY_NAMES[pattern.weekday],
            "note": pattern.note,
            "released": result.affected,
        },
        f"{carer.reference} never works {carers.WEEKDAY_NAMES[pattern.weekday]}s{released}",
    )
    return 0


def handle_patterns(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = _carer(ctx, args.reference)
    held = carers.patterns(ctx.database, carer.id)
    payload = [
        {"carer": carer.reference, "weekday": carers.WEEKDAY_NAMES[weekday], "note": note}
        for weekday, note in held
    ]
    ctx.emit(payload, render.patterns_text(carer.reference, held))
    return 0


def handle_leave(ctx: CliContext, args: argparse.Namespace) -> int:
    carer = _carer(ctx, args.reference)
    carers.add_leave(
        ctx.database,
        ctx.clock,
        carer_id=carer.id,
        starts_on=args.starts_on,
        ends_on=args.ends_on,
        reason=args.reason,
        release_visits=args.release,
        actor=ctx.require_actor(),
    )
    payload = {
        "carer": carer.reference,
        "from": args.starts_on.isoformat(),
        "to": args.ends_on.isoformat(),
        "released": args.release,
    }
    ctx.emit(
        payload,
        f"{carer.reference} unavailable {args.starts_on.isoformat()} to {args.ends_on.isoformat()}",
    )
    return 0


def register_carers(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """The carer themselves: skills, pay rate, leave, and the days they never work."""
    carer = subparsers.add_parser("carer", help="carers")
    actions = carer.add_subparsers(dest="command", required=True)

    add = actions.add_parser("add", help="register a carer")
    add.add_argument("--name", required=True)
    add.add_argument("--contract", type=int, required=True, help="contracted minutes per week")
    add.add_argument("--pay", required=True, type=common.cents, metavar="HOURLY")
    add.add_argument(
        "--type", type=common.enum_type(EmploymentType, "type"), default=EmploymentType.EMPLOYED
    )
    add.add_argument("--skill", action="append", metavar="SKILL")
    common.add_write_flags(add)
    add.set_defaults(handler=handle_add)

    rate = actions.add_parser("rate", help="schedule a pay rise")
    rate.add_argument("reference", metavar="REF")
    rate.add_argument("--from", dest="start", required=True, type=common.iso_date)
    rate.add_argument("--rate", required=True, type=common.cents, metavar="HOURLY")
    rate.add_argument("--note", default="")
    common.add_write_flags(rate)
    rate.set_defaults(handler=handle_carer_rate)
    rates = actions.add_parser("rates", help="a carer's pay schedule")
    rates.add_argument("reference", metavar="REF")
    common.add_json(rates)
    rates.set_defaults(handler=handle_carer_rates)
    listing = actions.add_parser("list", help="list carers")
    listing.add_argument("--status", type=common.enum_type(CarerStatus, "status"))
    listing.add_argument("--limit", type=int, default=200)
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    skill = actions.add_parser("skill", help="add a skill to a carer")
    skill.add_argument("reference")
    skill.add_argument("--skill", required=True)
    common.add_write_flags(skill)
    skill.set_defaults(handler=handle_skill)

    leave = actions.add_parser("leave", help="record unavailability")
    leave.add_argument("reference")
    leave.add_argument("--from", dest="starts_on", required=True, type=common.iso_date)
    leave.add_argument("--to", dest="ends_on", required=True, type=common.iso_date)
    leave.add_argument("--reason", required=True)
    leave.add_argument(
        "--release",
        action="store_true",
        help="return visits already assigned in that period to the unassigned pool",
    )
    common.add_write_flags(leave)
    leave.set_defaults(handler=handle_leave)
    pattern = actions.add_parser("pattern", help="a weekday this carer never works")
    pattern.add_argument("reference")
    pattern.add_argument("--weekday", required=True, type=common.weekday)
    pattern.add_argument("--note", default="")
    pattern.add_argument(
        "--release",
        action="store_true",
        help="return visits already assigned on that weekday to the unassigned pool",
    )
    common.add_write_flags(pattern)
    pattern.set_defaults(handler=handle_pattern)
    patterns = actions.add_parser("patterns", help="the weekdays this carer never works")
    patterns.add_argument("reference")
    common.add_json(patterns)
    patterns.set_defaults(handler=handle_patterns)
