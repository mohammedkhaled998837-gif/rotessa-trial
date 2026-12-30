"""Commands for a funder's contract, its rates and its statement."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import contract_review as review_render
from rotessa.cli.render import contract_timeline as timeline_render
from rotessa.cli.render import notice as notice_render
from rotessa.cli.render import terms as terms_render
from rotessa.cli.render import uplift as uplift_render
from rotessa.cli.render.billing import statement_csv
from rotessa.domain import arrears, parties, rates, statement, status
from rotessa.domain import contract_review as review_rules
from rotessa.domain import contract_timeline as timeline_rules
from rotessa.domain import notice as notice_rules
from rotessa.domain import terms as term_rules
from rotessa.domain import uplift as uplift_rules
from rotessa.errors import InputError
from rotessa.specs.enums import FunderStatus
from rotessa.store import notices as notice_store
from rotessa.store import parties as party_store
from rotessa.store import pricing
from rotessa.store import rates as rate_store
from rotessa.store import terms as term_store


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    funder = subparsers.add_parser("funder", help="funder contracts")
    funder_actions = funder.add_subparsers(dest="command", required=True)
    funder_add = funder_actions.add_parser("add", help="register a funder")
    funder_add.add_argument("--name", required=True)
    funder_add.add_argument("--rate", required=True, type=common.cents, metavar="HOURLY")
    funder_add.add_argument("--funded-minutes", type=int, help="funded minutes per client per week")
    funder_add.add_argument("--terms", type=int, default=30, help="payment terms in days")
    common.add_write_flags(funder_add)
    funder_add.set_defaults(handler=handle_funder_add)
    funder_status = funder_actions.add_parser("status", help="open or close a contract")
    funder_status.add_argument("reference", metavar="REF")
    funder_status.add_argument(
        "--status", required=True, type=common.enum_type(FunderStatus, "status")
    )
    funder_status.add_argument(
        "--reason",
        default="",
        help="what happened; needed to close the contract",
    )
    common.add_write_flags(funder_status)
    funder_status.set_defaults(handler=handle_funder_status)
    funder_rate = funder_actions.add_parser("rate", help="schedule a new hourly rate")
    funder_rate.add_argument("reference", metavar="REF")
    funder_rate.add_argument("--from", dest="start", required=True, type=common.iso_date)
    funder_rate.add_argument("--rate", required=True, type=common.cents, metavar="HOURLY")
    funder_rate.add_argument("--note", default="")
    common.add_write_flags(funder_rate)
    funder_rate.set_defaults(handler=handle_funder_rate)
    funder_rates = funder_actions.add_parser("rates", help="a funder's rate schedule")
    funder_rates.add_argument("reference", metavar="REF")
    common.add_json(funder_rates)
    funder_rates.set_defaults(handler=handle_funder_rates)
    funder_statement = funder_actions.add_parser(
        "statement", help="a funder's account over a period"
    )
    funder_statement.add_argument("reference", metavar="REF")
    funder_statement.add_argument("--from", dest="start", required=True, type=common.iso_date)
    funder_statement.add_argument("--to", dest="end", required=True, type=common.iso_date)
    funder_statement.add_argument(
        "--csv", action="store_true", help="print the account as CSV for a spreadsheet"
    )
    common.add_json(funder_statement)
    funder_statement.set_defaults(handler=handle_funder_statement)
    funder_retention = funder_actions.add_parser(
        "retention", help="the share of each invoice this funder keeps back"
    )
    funder_retention.add_argument("reference")
    funder_retention.add_argument(
        "--percent", required=True, type=common.rate_bp, metavar="PERCENT"
    )
    funder_retention.add_argument(
        "--from", dest="start", type=common.iso_date, help="first day, defaults to today"
    )
    common.add_write_flags(funder_retention)
    funder_retention.set_defaults(handler=handle_funder_retention)
    cap = funder_actions.add_parser("cap", help="change the weekly funded minutes per client")
    cap.add_argument("reference")
    cap.add_argument("--from", dest="start", required=True, type=common.iso_date)
    limit = cap.add_mutually_exclusive_group(required=True)
    limit.add_argument("--funded-minutes", "--minutes", type=int)
    limit.add_argument("--unlimited", action="store_true")
    common.add_write_flags(cap)
    cap.set_defaults(handler=handle_funder_cap)
    funder_limit = funder_actions.add_parser(
        "limit", help="the arrears this funder may reach before a new invoice"
    )
    funder_limit.add_argument("reference")
    funder_limit.add_argument("--amount", required=True, type=common.cents, metavar="MONEY")
    common.add_write_flags(funder_limit)
    funder_limit.set_defaults(handler=handle_funder_limit)
    funder_terms = funder_actions.add_parser("terms", help="agree a contract's terms")
    terms_actions = funder_terms.add_subparsers(dest="terms_command", required=True)
    terms_add = terms_actions.add_parser("add", help="record a dated set of terms")
    terms_add.add_argument("reference", metavar="REF")
    terms_add.add_argument("--from", dest="start", required=True, type=common.iso_date)
    terms_add.add_argument(
        "--minimum-minutes", type=int, required=True, help="the weekly floor in minutes"
    )
    terms_add.add_argument("--notice-days", type=int, required=True)
    terms_add.add_argument("--uplift", type=common.rate_bp, default=0, metavar="PERCENT")
    terms_add.add_argument("--note", default="")
    common.add_write_flags(terms_add)
    terms_add.set_defaults(handler=handle_funder_terms_add)
    terms_show = terms_actions.add_parser("show", help="the terms in force, or the schedule")
    terms_show.add_argument("reference", metavar="REF")
    terms_show.add_argument("--on", type=common.iso_date, help="the day to read them for")
    common.add_json(terms_show)
    terms_show.set_defaults(handler=handle_funder_terms_show)
    terms_headroom = terms_actions.add_parser(
        "headroom", help="one week measured against the weekly floor"
    )
    terms_headroom.add_argument("reference", metavar="REF")
    terms_headroom.add_argument("--week", required=True, type=common.iso_date)
    common.add_json(terms_headroom)
    terms_headroom.set_defaults(handler=handle_funder_terms_headroom)
    terms_timeline = terms_actions.add_parser(
        "timeline", help="every dated change to the contract, rate and terms together"
    )
    terms_timeline.add_argument("reference", metavar="REF")
    common.add_json(terms_timeline)
    terms_timeline.set_defaults(handler=handle_funder_terms_timeline)
    terms_review = terms_actions.add_parser(
        "review", help="the whole contract on one morning, for a renewal decision"
    )
    terms_review.add_argument("reference", metavar="REF")
    terms_review.add_argument("--as-of", dest="as_of", required=True, type=common.iso_date)
    terms_review.add_argument("--weeks", type=int, default=8)
    common.add_json(terms_review)
    terms_review.set_defaults(handler=handle_funder_terms_review)
    terms_uplift = terms_actions.add_parser(
        "uplift", help="apply the uplift the terms carry to the contract's rate"
    )
    terms_uplift.add_argument("reference", metavar="REF")
    terms_uplift.add_argument("--from", dest="start", required=True, type=common.iso_date)
    terms_uplift.add_argument(
        "--dry-run", action="store_true", help="print the new rate without writing it"
    )
    common.add_write_flags(terms_uplift)
    terms_uplift.set_defaults(handler=handle_funder_terms_uplift)
    funder_notice = funder_actions.add_parser("notice", help="notice served on a contract")
    notice_actions = funder_notice.add_subparsers(dest="notice_command", required=True)
    notice_serve = notice_actions.add_parser("serve", help="record that notice was served")
    notice_serve.add_argument("reference", metavar="REF")
    notice_serve.add_argument("--on", dest="served_on", required=True, type=common.iso_date)
    notice_serve.add_argument("--note", default="")
    common.add_write_flags(notice_serve)
    notice_serve.set_defaults(handler=handle_funder_notice_serve)
    notice_withdraw = notice_actions.add_parser(
        "withdraw", help="withdraw the notice still standing on a contract"
    )
    notice_withdraw.add_argument("reference", metavar="REF")
    notice_withdraw.add_argument("--on", dest="withdrawn_on", required=True, type=common.iso_date)
    common.add_write_flags(notice_withdraw)
    notice_withdraw.set_defaults(handler=handle_funder_notice_withdraw)
    notice_list = notice_actions.add_parser("list", help="the notice served on a contract")
    notice_list.add_argument("reference", metavar="REF")
    common.add_json(notice_list)
    notice_list.set_defaults(handler=handle_funder_notice_list)
    funder_list = funder_actions.add_parser("list", help="list funders")
    funder_list.add_argument("--limit", type=int, default=100)
    common.add_json(funder_list)
    funder_list.set_defaults(handler=handle_funder_list)


def handle_funder_add(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = parties.create_funder(
        ctx.database,
        ctx.clock,
        name=args.name,
        hourly_rate_cents=args.rate,
        funded_minutes_per_week=args.funded_minutes,
        payment_terms_days=args.terms,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        {"reference": funder.reference, "arrears_limit_cents": funder.arrears_limit_cents},
        render.funders_text([funder]),
    )
    return 0


def handle_funder_status(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = parties.require_funder(ctx.database, args.reference)
    updated = status.set_funder_status(
        ctx.database,
        ctx.clock,
        funder_id=funder.id,
        status=args.status,
        actor=ctx.require_actor(),
        reason=args.reason,
    )
    updated = pricing.funder_on(ctx.database, updated, ctx.clock.today())
    ctx.emit(render.funder_payload(updated), render.funders_text([updated]))
    return 0


def handle_funder_rate(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = parties.require_funder(ctx.database, args.reference)
    rate = rates.schedule_funder_rate(
        ctx.database,
        ctx.clock,
        funder=funder,
        effective_from=args.start,
        hourly_rate_cents=args.rate,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(render.rate_payload(rate), render.rates_text([rate]))
    return 0


def handle_funder_rates(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = party_store.find_funder(ctx.database, args.reference)
    if funder is None:
        raise InputError("no funder with that reference", context={"reference": args.reference})
    records = rate_store.schedule_for(
        ctx.database, rate_store.FUNDER_SCHEDULE, funder.id, rate_store.funder_rate
    )
    ctx.emit([render.rate_payload(record) for record in records], render.rates_text(records))
    return 0


def handle_funder_statement(ctx: CliContext, args: argparse.Namespace) -> int:
    account = statement.for_funder(
        ctx.database, funder_reference=args.reference, start=args.start, end=args.end
    )
    if args.csv:
        ctx.emit(render.statement_payload(account), statement_csv(account))
        return 0
    ctx.emit(render.statement_payload(account), render.statement_text(account))
    return 0


def handle_funder_list(ctx: CliContext, args: argparse.Namespace) -> int:
    records = party_store.list_funders(ctx.database, limit=args.limit, as_of=ctx.clock.today())
    ctx.emit([render.funder_payload(record) for record in records], render.funders_text(records))
    return 0


def handle_funder_retention(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = arrears.set_retention(
        ctx.database,
        ctx.clock,
        funder_reference=args.reference,
        retained_bp=args.percent,
        effective_from=args.start,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        {
            "reference": funder.reference,
            "retained_bp": funder.retained_bp,
            "effective_from": (args.start or ctx.clock.today()).isoformat(),
        },
        f"{funder.reference} retention {funder.retained_bp / 100:.2f}% "
        f"from {args.start or ctx.clock.today()}",
    )
    return 0


def handle_funder_cap(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = arrears.set_cap(
        ctx.database,
        ctx.clock,
        funder_reference=args.reference,
        funded_minutes=args.funded_minutes,
        effective_from=args.start,
        actor=ctx.require_actor(),
    )
    value = "unlimited" if args.unlimited else f"{args.funded_minutes} minutes"
    ctx.emit(
        {
            "reference": funder.reference,
            "funded_minutes_per_week": funder.funded_minutes_per_week,
            "effective_from": args.start.isoformat(),
        },
        f"{funder.reference} weekly cap {value} from {args.start}",
    )
    return 0


def handle_funder_limit(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = arrears.set_arrears_limit(
        ctx.database,
        ctx.clock,
        funder_reference=args.reference,
        limit_cents=args.amount,
        actor=ctx.require_actor(),
    )
    funder = pricing.funder_on(ctx.database, funder, ctx.clock.today())
    ctx.emit(
        {"reference": funder.reference, "arrears_limit_cents": funder.arrears_limit_cents},
        render.funders_text([funder]),
    )
    return 0


def handle_funder_terms_add(ctx: CliContext, args: argparse.Namespace) -> int:
    terms = term_rules.agree_terms(
        ctx.database,
        ctx.clock,
        funder_reference=args.reference,
        effective_from=args.start,
        minimum_weekly_minutes=args.minimum_minutes,
        notice_days=args.notice_days,
        uplift_bp=args.uplift,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(terms_render.terms_payload(terms), terms_render.terms_text([terms], heading="Agreed"))
    return 0


def handle_funder_terms_show(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = parties.require_funder(ctx.database, args.reference)
    if args.on is None:
        schedule = term_store.for_funder(ctx.database, funder.id)
        ctx.emit(
            {"funder_id": funder.id, "terms": [terms_render.terms_payload(t) for t in schedule]},
            terms_render.terms_text(schedule),
        )
        return 0
    terms = term_store.terms_on(ctx.database, funder.id, args.on)
    if terms is None:
        ctx.emit({"funder_id": funder.id, "terms": None}, "No terms agreed by that day.")
        return 0
    ctx.emit(terms_render.terms_payload(terms), terms_render.terms_text([terms]))
    return 0


def handle_funder_terms_headroom(ctx: CliContext, args: argparse.Namespace) -> int:
    headroom = term_rules.week_headroom(
        ctx.database, funder_reference=args.reference, week_start=args.week
    )
    payload = {
        "funder_reference": headroom.funder_reference,
        "week_start": headroom.week_start.isoformat(),
        "minimum_minutes": headroom.minimum_minutes,
        "delivered_minutes": headroom.delivered_minutes,
        "shortfall_minutes": headroom.shortfall_minutes,
        "met": headroom.met,
    }
    verdict = "met" if headroom.met else f"{headroom.shortfall_minutes} minutes short"
    ctx.emit(
        payload,
        f"{headroom.funder_reference} week of {headroom.week_start.isoformat()}: "
        f"{headroom.delivered_minutes} of {headroom.minimum_minutes} minutes, {verdict}",
    )
    return 0


def handle_funder_terms_uplift(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.dry_run:
        plan = uplift_rules.plan_uplift(
            ctx.database, funder_reference=args.reference, from_day=args.start
        )
        ctx.emit(uplift_render.uplift_payload(plan), uplift_render.uplift_text(plan, applied=False))
        return 0
    step, _ = uplift_rules.apply_uplift(
        ctx.database,
        ctx.clock,
        funder_reference=args.reference,
        from_day=args.start,
        actor=ctx.require_actor(),
    )
    ctx.emit(uplift_render.uplift_payload(step), uplift_render.uplift_text(step, applied=True))
    return 0


def handle_funder_terms_review(ctx: CliContext, args: argparse.Namespace) -> int:
    review = review_rules.review_contract(
        ctx.database,
        funder_reference=args.reference,
        as_of=args.as_of,
        weeks=args.weeks,
    )
    ctx.emit(review_render.review_payload(review), review_render.review_text(review))
    return 0


def handle_funder_terms_timeline(ctx: CliContext, args: argparse.Namespace) -> int:
    timeline = timeline_rules.contract_timeline(ctx.database, funder_reference=args.reference)
    ctx.emit(timeline_render.timeline_payload(timeline), timeline_render.timeline_text(timeline))
    return 0


def handle_funder_notice_serve(ctx: CliContext, args: argparse.Namespace) -> int:
    notice = notice_rules.serve_notice(
        ctx.database,
        ctx.clock,
        funder_reference=args.reference,
        served_on=args.served_on,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(notice_render.notice_payload(notice), notice_render.notices_text([notice]))
    return 0


def handle_funder_notice_list(ctx: CliContext, args: argparse.Namespace) -> int:
    funder = parties.require_funder(ctx.database, args.reference)
    notices = notice_store.for_funder(ctx.database, funder.id)
    ctx.emit(
        [notice_render.notice_payload(notice) for notice in notices],
        notice_render.notices_text(notices),
    )
    return 0


def handle_funder_notice_withdraw(ctx: CliContext, args: argparse.Namespace) -> int:
    notice = notice_rules.withdraw_notice(
        ctx.database,
        funder_reference=args.reference,
        withdrawn_on=args.withdrawn_on,
        actor=ctx.require_actor(),
    )
    ctx.emit(notice_render.notice_payload(notice), notice_render.notices_text([notice]))
    return 0
