"""Commands for the client risk register."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import risks as risk_service
from rotessa.specs.enums import RiskKind, RiskLevel


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    risk = subparsers.add_parser("risk", help="client risk register")
    actions = risk.add_subparsers(dest="command", required=True)

    add = actions.add_parser("add", help="record an assessment on a client")
    add.add_argument("client", metavar="REF")
    add.add_argument("--kind", required=True, type=common.enum_type(RiskKind, "kind"))
    add.add_argument("--level", required=True, type=common.enum_type(RiskLevel, "level"))
    add.add_argument("--assessment", required=True)
    add.add_argument("--assessed", dest="assessed_on", required=True, type=common.iso_date)
    add.add_argument("--review", dest="review_due_on", type=common.iso_date)
    common.add_write_flags(add)
    add.set_defaults(handler=handle_add)

    listing = actions.add_parser("list", help="the risks in force for one client")
    listing.add_argument("client", metavar="REF")
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)

    overdue = actions.add_parser("reviews", help="assessments whose review date has passed")
    overdue.add_argument("--as-of", dest="as_of", type=common.iso_date)
    common.add_json(overdue)
    overdue.set_defaults(handler=handle_reviews)


def handle_add(ctx: CliContext, args: argparse.Namespace) -> int:
    risk = risk_service.assess(
        ctx.database,
        ctx.clock,
        client_id=common.client_or_refuse(ctx.database, args.client),
        kind=args.kind,
        level=args.level,
        assessment=args.assessment,
        assessed_on=args.assessed_on,
        review_due_on=args.review_due_on,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.risk_payload(risk), render.risks_text([risk]))
    return 0


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    client_id = common.client_or_refuse(ctx.database, args.client)
    risks = list(risk_service.current(ctx.database, client_id).values())
    ctx.emit([render.risk_payload(risk) for risk in risks], render.risks_text(risks))
    return 0


def handle_reviews(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of if args.as_of is not None else ctx.clock.today()
    rows = risk_service.reviews_due(ctx.database, as_of=as_of)
    ctx.emit([render.risk_payload(row) for row in rows], render.risks_text(rows))
    return 1 if rows else 0
