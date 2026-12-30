"""Commands for a client's care plan: what happens, when, and for how long."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import clients, common, funders
from rotessa.cli.context import CliContext
from rotessa.domain import plans
from rotessa.errors import InputError
from rotessa.store import plans as plan_store


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    funders.register(subparsers)
    clients.register(subparsers)
    plan = subparsers.add_parser("plan", help="care plans")
    plan_actions = plan.add_subparsers(dest="command", required=True)
    plan_add = plan_actions.add_parser("add", help="start a care plan")
    plan_add.add_argument("client", metavar="REF")
    plan_add.add_argument("--starts", required=True, type=common.iso_date, metavar="YYYY-MM-DD")
    plan_add.add_argument("--ends", type=common.iso_date, metavar="YYYY-MM-DD")
    plan_add.add_argument("--review-due", type=common.iso_date, metavar="YYYY-MM-DD")
    common.add_write_flags(plan_add)
    plan_add.set_defaults(handler=handle_plan_add)
    plan_line = plan_actions.add_parser("line", help="add a weekly visit line to a plan")
    plan_line.add_argument("client", metavar="REF")
    plan_line.add_argument("--weekday", required=True, type=common.weekday)
    plan_line.add_argument("--from", dest="window_start", required=True, type=common.clock_time)
    plan_line.add_argument("--to", dest="window_end", required=True, type=common.clock_time)
    plan_line.add_argument("--minutes", required=True, type=int, help="duration of the visit")
    plan_line.add_argument("--task", required=True)
    plan_line.add_argument("--skill", help="skill the carer must hold")
    common.add_write_flags(plan_line)
    plan_line.set_defaults(handler=handle_plan_line)
    plan_review = plan_actions.add_parser("review", help="record a plan review and roll it forward")
    plan_review.add_argument("client", metavar="REF")
    plan_review.add_argument("--on", dest="reviewed_on", required=True, type=common.iso_date)
    plan_review.add_argument("--next-due", dest="next_due", type=common.iso_date)
    plan_review.add_argument("--note", default="")
    common.add_write_flags(plan_review)
    plan_review.set_defaults(handler=handle_plan_review)
    plan_history = plan_actions.add_parser("history", help="every version of a client's plan")
    plan_history.add_argument("client", metavar="REF")
    common.add_json(plan_history)
    plan_history.set_defaults(handler=handle_plan_history)
    plan_show = plan_actions.add_parser("show", help="show a client's active plan")
    plan_show.add_argument("client", metavar="REF")
    common.add_json(plan_show)
    plan_show.set_defaults(handler=handle_plan_show)


def handle_plan_add(ctx: CliContext, args: argparse.Namespace) -> int:
    client = clients.require_client(ctx, args.client)
    plan = plans.create_plan(
        ctx.database,
        ctx.clock,
        client_id=client.id,
        starts_on=args.starts,
        actor=ctx.require_actor(),
        ends_on=args.ends,
        review_due_on=args.review_due,
    )
    ctx.emit(render.plan_payload(plan, []), render.plan_text(plan, []))
    return 0


def handle_plan_line(ctx: CliContext, args: argparse.Namespace) -> int:
    client = clients.require_client(ctx, args.client)
    plan = plan_store.active_plan_for(ctx.database, client.id)
    if plan is None:
        raise InputError(
            "that client has no active care plan",
            hint="create one with: rotessa plan add",
            context={"client": client.reference},
        )
    plans.add_plan_line(
        ctx.database,
        ctx.clock,
        plan_id=plan.id,
        weekday_value=args.weekday,
        window_start=args.window_start,
        window_end=args.window_end,
        duration_minutes=args.minutes,
        task=args.task,
        required_skill=args.skill,
        actor=ctx.require_actor(),
    )
    visits = plan_store.plan_visits_for(ctx.database, plan.id)
    ctx.emit(render.plan_payload(plan, visits), render.plan_text(plan, visits))
    return 0


def handle_plan_show(ctx: CliContext, args: argparse.Namespace) -> int:
    client = clients.require_client(ctx, args.client)
    plan = plan_store.active_plan_for(ctx.database, client.id)
    if plan is None:
        raise InputError(
            "that client has no active care plan", context={"client": client.reference}
        )
    visits = plan_store.plan_visits_for(ctx.database, plan.id)
    ctx.emit(render.plan_payload(plan, visits), render.plan_text(plan, visits))
    return 0


def handle_plan_review(ctx: CliContext, args: argparse.Namespace) -> int:
    client = clients.require_client(ctx, args.client)
    plan = plans.review_plan(
        ctx.database,
        ctx.clock,
        client_id=client.id,
        reviewed_on=args.reviewed_on,
        next_due_on=args.next_due,
        note=args.note,
        actor=ctx.require_actor(),
    )
    lines = plan_store.plan_visits_for(ctx.database, plan.id)
    ctx.emit(render.plan_payload(plan, lines), render.plan_text(plan, lines))
    return 0


def handle_plan_history(ctx: CliContext, args: argparse.Namespace) -> int:
    client = clients.require_client(ctx, args.client)
    plans = plan_store.plans_for(ctx.database, client.id)
    ctx.emit(
        [
            {
                "version": plan.version,
                "state": str(plan.state),
                "starts_on": plan.starts_on.isoformat(),
                "ends_on": plan.ends_on.isoformat() if plan.ends_on else None,
                "review_due_on": plan.review_due_on.isoformat() if plan.review_due_on else None,
                "lines": len(plan_store.plan_visits_for(ctx.database, plan.id)),
            }
            for plan in plans
        ],
        render.plans_text(plans),
    )
    return 0
