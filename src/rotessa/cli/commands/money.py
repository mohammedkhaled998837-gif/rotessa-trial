"""Commands for invoicing, payments, pay runs and reporting."""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.commands.invoice_money import (
    add_history_parser,
    handle_allocate,
    handle_credit,
    handle_credits,
    handle_instalments,
    handle_pay,
    handle_plan,
    handle_plan_cancel,
    handle_refund,
    handle_refunds,
    handle_reminders,
    handle_void,
    handle_write_off,
    handle_write_offs,
)
from rotessa.cli.commands.invoice_money import emit_invoice as _emit_invoice
from rotessa.cli.context import CliContext
from rotessa.domain import billing, disputes, reminders
from rotessa.errors import InputError
from rotessa.specs.enums import PaymentMethod, ReminderChannel
from rotessa.store import billing as billing_store
from rotessa.store import ledger, pricing
from rotessa.store import parties as party_store
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store import write_offs as write_off_store


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    """The invoice group, registered in the three stages an invoice lives through."""
    invoice = subparsers.add_parser("invoice", help="funder invoices")
    actions = invoice.add_subparsers(dest="command", required=True)
    _register_lifecycle(actions)
    _register_money(actions)
    _register_disputes(actions)


def _register_lifecycle(
    actions: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    """Drafting it, issuing it, reading it, and chasing it."""

    build = actions.add_parser("build", help="draft an invoice for a funder's period")
    build.add_argument("--funder", required=True, metavar="REF")
    build.add_argument("--from", dest="start", required=True, type=common.iso_date)
    build.add_argument("--to", dest="end", required=True, type=common.iso_date)
    build.add_argument(
        "--tax-bp",
        type=int,
        default=None,
        help="override the saved or dated tax rate in basis points",
    )
    build.add_argument("--tax-reason", help="why the tax rate was entered by hand")
    build.add_argument("--description", help="description printed beside the funded minutes")
    common.add_write_flags(build)
    build.set_defaults(handler=handle_build)

    issue = actions.add_parser("issue", help="issue a draft invoice")
    issue.add_argument("number")
    issue.add_argument("--on", type=common.iso_date)
    common.add_write_flags(issue)
    issue.set_defaults(handler=handle_issue)

    remind = actions.add_parser("remind", help="record a chase for an unpaid invoice")
    remind.add_argument("number")
    remind.add_argument(
        "--channel", required=True, type=common.enum_type(ReminderChannel, "channel")
    )
    remind.add_argument("--on", dest="sent_on", type=common.iso_date)
    remind.add_argument("--note", default="")
    common.add_write_flags(remind)
    remind.set_defaults(handler=handle_remind)

    show = actions.add_parser("show", help="show one invoice")
    show.add_argument("number")
    common.add_json(show)
    show.set_defaults(handler=handle_show)

    add_history_parser(actions)

    listing = actions.add_parser("list", help="list invoices")
    listing.add_argument("--funder", metavar="REF")
    listing.add_argument("--limit", type=int, default=50)
    common.add_json(listing)
    listing.set_defaults(handler=handle_list)


def _register_money(
    actions: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    """Money against it: credit notes, payments, the void, one transfer split."""
    credit = actions.add_parser("credit", help="reduce an invoice with a credit note")
    credit.add_argument("number")
    credit.add_argument("--amount", required=True, type=common.cents, metavar="MONEY")
    credit.add_argument("--reason", required=True)
    credit.add_argument("--on", type=common.iso_date)
    common.add_write_flags(credit)
    credit.set_defaults(handler=handle_credit)
    refund = actions.add_parser("refund", help="send money back to a funder")
    refund.add_argument("number")
    refund.add_argument("--amount", required=True, type=common.cents, metavar="MONEY")
    refund.add_argument("--reason", required=True)
    refund.add_argument("--on", type=common.iso_date)
    common.add_write_flags(refund)
    refund.set_defaults(handler=handle_refund)
    refund_list = actions.add_parser("refunds", help="refunds sent on an invoice")
    refund_list.add_argument("number")
    common.add_json(refund_list)
    refund_list.set_defaults(handler=handle_refunds)
    plan = actions.add_parser("plan", help="agree a schedule of instalments")
    plan.add_argument("number")
    plan.add_argument("--instalments", required=True, type=int, metavar="N")
    plan.add_argument("--first", required=True, type=common.iso_date, metavar="DATE")
    plan.add_argument("--every", type=int, default=30, metavar="DAYS")
    common.add_write_flags(plan)
    plan.set_defaults(handler=handle_plan)
    cancel_plan = actions.add_parser("plan-cancel", help="withdraw an agreed schedule")
    cancel_plan.add_argument("number")
    cancel_plan.add_argument("--reason", required=True)
    common.add_write_flags(cancel_plan)
    cancel_plan.set_defaults(handler=handle_plan_cancel)
    schedule = actions.add_parser("instalments", help="the schedule agreed on an invoice")
    schedule.add_argument("number")
    common.add_json(schedule)
    schedule.set_defaults(handler=handle_instalments)
    write_off = actions.add_parser("write-off", help="give up on collecting a balance")
    write_off.add_argument("number")
    write_off.add_argument("--amount", required=True, type=common.cents, metavar="MONEY")
    write_off.add_argument("--reason", required=True)
    write_off.add_argument("--on", type=common.iso_date)
    common.add_write_flags(write_off)
    write_off.set_defaults(handler=handle_write_off)
    write_off_list = actions.add_parser("write-offs", help="write-offs recorded on an invoice")
    write_off_list.add_argument("number")
    common.add_json(write_off_list)
    write_off_list.set_defaults(handler=handle_write_offs)
    note_list = actions.add_parser("credits", help="credit notes on an invoice")
    note_list.add_argument("number")
    common.add_json(note_list)
    note_list.set_defaults(handler=handle_credits)


def _register_disputes(
    actions: argparse._SubParsersAction[argparse.ArgumentParser],
) -> None:
    """The part a funder is holding back while they query it."""
    reminder_list = actions.add_parser("reminders", help="chases recorded on an invoice")
    reminder_list.add_argument("number")
    common.add_json(reminder_list)
    reminder_list.set_defaults(handler=handle_reminders)

    dispute = actions.add_parser(
        "dispute", help="hold part of an invoice while the funder queries it"
    )
    dispute.add_argument("number")
    dispute.add_argument("--amount", required=True, type=common.cents, metavar="MONEY")
    dispute.add_argument("--reason", required=True)
    dispute.add_argument("--on", type=common.iso_date)
    common.add_write_flags(dispute)
    dispute.set_defaults(handler=handle_dispute)

    dispute_list = actions.add_parser("disputes", help="disputes raised on an invoice")
    dispute_list.add_argument("number")
    common.add_json(dispute_list)
    dispute_list.set_defaults(handler=handle_disputes)

    settle = actions.add_parser(
        "settle", help="close a dispute as accepted (credit it) or rejected"
    )
    settle.add_argument("dispute_id")
    settle.add_argument("--outcome", required=True, choices=disputes.OUTCOMES)
    settle.add_argument("--note")
    settle.add_argument("--on", type=common.iso_date)
    common.add_write_flags(settle)
    settle.set_defaults(handler=handle_settle)

    pay = actions.add_parser("pay", help="record a payment")
    pay.add_argument("number")
    pay.add_argument("--amount", required=True, type=common.cents, metavar="AMOUNT")
    pay.add_argument(
        "--method",
        type=common.enum_type(PaymentMethod, "method"),
        default=PaymentMethod.BANK_TRANSFER,
    )
    pay.add_argument("--on", type=common.iso_date)
    pay.add_argument("--reference")
    common.add_write_flags(pay)
    pay.set_defaults(handler=handle_pay)

    allocate = actions.add_parser(
        "allocate", help="spread one payment across a funder's oldest unpaid invoices"
    )
    allocate.add_argument("--funder", required=True, metavar="REF")
    allocate.add_argument("--amount", required=True, type=common.cents, metavar="AMOUNT")
    allocate.add_argument(
        "--method",
        type=common.enum_type(PaymentMethod, "method"),
        default=PaymentMethod.BANK_TRANSFER,
    )
    allocate.add_argument("--on", type=common.iso_date)
    allocate.add_argument("--reference")
    common.add_write_flags(allocate)
    allocate.set_defaults(handler=handle_allocate)

    void = actions.add_parser("void", help="cancel an unpaid invoice")
    void.add_argument("number")
    void.add_argument("--reason", required=True)
    common.add_write_flags(void)
    void.set_defaults(handler=handle_void)


def handle_remind(ctx: CliContext, args: argparse.Namespace) -> int:
    reminder = reminders.remind(
        ctx.database,
        ctx.clock,
        number=args.number,
        channel=args.channel,
        sent_on=args.sent_on,
        note=args.note,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        {
            "invoice": args.number,
            "sent_on": reminder.sent_on.isoformat(),
            "channel": str(reminder.channel),
            "note": reminder.note,
        },
        f"reminder recorded for {args.number} on {reminder.sent_on.isoformat()} "
        f"by {reminder.channel}",
    )
    return 0


def handle_build(ctx: CliContext, args: argparse.Namespace) -> int:
    invoice = billing.build_invoice(
        ctx.database,
        ctx.clock,
        funder_reference=args.funder,
        period_start=args.start,
        period_end=args.end,
        actor=ctx.require_actor(),
        tax_bp=args.tax_bp,
        tax_reason=args.tax_reason,
        description=args.description,
    )
    return _emit_invoice(ctx, invoice.number)


def handle_issue(ctx: CliContext, args: argparse.Namespace) -> int:
    invoice = billing.issue_invoice(
        ctx.database, ctx.clock, number=args.number, actor=ctx.require_actor(), issued_on=args.on
    )
    return _emit_invoice(ctx, invoice.number)


def handle_show(ctx: CliContext, args: argparse.Namespace) -> int:
    return _emit_invoice(ctx, args.number)


def handle_list(ctx: CliContext, args: argparse.Namespace) -> int:
    funder_id = None
    if args.funder:
        funder = party_finder(ctx, args.funder)
        funder_id = funder
    records = billing_store.list_invoices(ctx.database, funder_id=funder_id, limit=args.limit)
    rows = [
        [
            record.number,
            str(record.state),
            record.period_start.isoformat(),
            record.period_end.isoformat(),
            render.money(record.total_cents),
            render.money(billing_store.outstanding(ctx.database, record.id)),
        ]
        for record in records
    ]
    text = (
        render.table(["Number", "State", "From", "To", "Total", "Outstanding"], rows)
        if rows
        else "No invoices."
    )
    return common.emit_listing(
        ctx,
        [
            {
                "number": record.number,
                "state": str(record.state),
                "period_start": record.period_start.isoformat(),
                "period_end": record.period_end.isoformat(),
                "total_cents": record.total_cents,
                "outstanding_cents": billing_store.outstanding(ctx.database, record.id),
            }
            for record in records
        ],
        text,
    )


def party_finder(ctx: CliContext, reference: str) -> str:
    funder = party_store.find_funder_any(ctx.database, reference)
    if funder is None:
        raise InputError("no funder with that reference or id", context={"reference": reference})
    return funder.id


def handle_dispute(ctx: CliContext, args: argparse.Namespace) -> int:
    dispute = disputes.open_dispute(
        ctx.database,
        ctx.clock,
        number=args.number,
        amount_cents=args.amount,
        reason=args.reason,
        opened_on=args.on,
        actor=ctx.require_actor(),
    )
    invoice = billing_store.find_invoice(ctx.database, args.number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": args.number})
    ctx.emit(
        {
            **render.invoice_payload(
                invoice,
                billing_store.lines_for(ctx.database, invoice.id),
                payment_store.payments_for(ctx.database, invoice.id),
                terms=pricing.for_invoice(ctx.database, invoice.id),
                disputed_cents=billing_store.open_disputed(ctx.database, invoice.id),
                due_cents=billing_store.outstanding(ctx.database, invoice.id),
                refunded_cents=refund_store.total(ctx.database, invoice.id),
                carried_cents=ledger.carried_reductions(ctx.database, invoice.id).get(
                    invoice.id, 0
                ),
                written_off_cents=write_off_store.total(ctx.database, invoice.id),
            ),
            "dispute": render.dispute_payload(dispute),
        },
        f"disputed {args.amount} cents on {invoice.number} ({dispute.id}); "
        "it is out of the due figure until it is settled",
    )
    return 0


def handle_disputes(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = disputes.disputes_for(ctx.database, args.number)
    ctx.emit(
        [render.dispute_payload(row) for row in rows],
        render.disputes_text(rows),
    )
    return 0


def handle_settle(ctx: CliContext, args: argparse.Namespace) -> int:
    invoice, dispute = disputes.settle_dispute(
        ctx.database,
        ctx.clock,
        dispute_id=args.dispute_id,
        outcome=args.outcome,
        note=args.note,
        resolved_on=args.on,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        {
            **render.invoice_payload(
                invoice,
                billing_store.lines_for(ctx.database, invoice.id),
                payment_store.payments_for(ctx.database, invoice.id),
                terms=pricing.for_invoice(ctx.database, invoice.id),
                disputed_cents=billing_store.open_disputed(ctx.database, invoice.id),
                due_cents=billing_store.outstanding(ctx.database, invoice.id),
                refunded_cents=refund_store.total(ctx.database, invoice.id),
                carried_cents=ledger.carried_reductions(ctx.database, invoice.id).get(
                    invoice.id, 0
                ),
                written_off_cents=write_off_store.total(ctx.database, invoice.id),
            ),
            "dispute": render.dispute_payload(dispute),
        },
        f"{invoice.number}  [{invoice.state}]  dispute {dispute.id} {dispute.outcome}",
    )
    return 0
