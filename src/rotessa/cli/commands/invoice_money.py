"""The money commands against an invoice: credit notes, payments, one transfer.

They are separate from the invoice's own life - drafted, issued, read, chased -
because they move money rather than describe it, and because the invoice module had
grown past the size this repository allows a file to reach.
"""

from __future__ import annotations

import argparse
from dataclasses import asdict

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.cli.render import collection as collection_render
from rotessa.cli.render import invoice_history as history_render
from rotessa.domain import instalments as instalment_rules
from rotessa.domain import invoice_history, payments, reminders
from rotessa.domain import refunds as refund_rules
from rotessa.domain import write_offs as write_off_rules
from rotessa.errors import InputError
from rotessa.store import billing as billing_store
from rotessa.store import ledger, pricing
from rotessa.store import payments as payment_store
from rotessa.store import refunds as refund_store
from rotessa.store import write_offs as write_off_store
from rotessa.store.settings import agency_name


def handle_credit(ctx: CliContext, args: argparse.Namespace) -> int:
    invoice = payments.credit_invoice(
        ctx.database,
        ctx.clock,
        number=args.number,
        amount_cents=args.amount,
        reason=args.reason,
        issued_on=args.on,
        actor=ctx.require_actor(),
    )
    return emit_invoice(ctx, invoice.number)


def handle_credits(ctx: CliContext, args: argparse.Namespace) -> int:
    notes = payments.credits_for(ctx.database, args.number)
    ctx.emit([render.credit_payload(note) for note in notes], render.credits_text(notes))
    return 0


def handle_refund(ctx: CliContext, args: argparse.Namespace) -> int:
    record = refund_rules.refund(
        ctx.database,
        ctx.clock,
        number=args.number,
        amount_cents=args.amount,
        reason=args.reason,
        refunded_on=args.on,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        collection_render.refund_payload(record),
        collection_render.refunds_text([record]),
    )
    return 0


def handle_refunds(ctx: CliContext, args: argparse.Namespace) -> int:
    sent = refund_rules.refunds_for(ctx.database, args.number)
    ctx.emit(
        [collection_render.refund_payload(row) for row in sent],
        collection_render.refunds_text(sent),
    )
    return 0


def handle_plan(ctx: CliContext, args: argparse.Namespace) -> int:
    agreed = instalment_rules.plan(
        ctx.database,
        ctx.clock,
        number=args.number,
        parts=args.instalments,
        first_due=args.first,
        every_days=args.every,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        [collection_render.instalment_payload(row) for row in agreed],
        collection_render.instalments_text(agreed),
    )
    return 0


def handle_instalments(ctx: CliContext, args: argparse.Namespace) -> int:
    agreed = instalment_rules.schedule_for(ctx.database, args.number)
    ctx.emit(
        [collection_render.instalment_payload(row) for row in agreed],
        collection_render.instalments_text(agreed),
    )
    return 0


def handle_plan_cancel(ctx: CliContext, args: argparse.Namespace) -> int:
    parts = instalment_rules.cancel(
        ctx.database,
        ctx.clock,
        number=args.number,
        reason=args.reason,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        {"number": args.number, "parts_removed": parts}, f"Schedule cancelled ({parts} parts)."
    )
    return 0


def handle_write_off(ctx: CliContext, args: argparse.Namespace) -> int:
    invoice = write_off_rules.write_off(
        ctx.database,
        ctx.clock,
        number=args.number,
        amount_cents=args.amount,
        reason=args.reason,
        written_off_on=args.on,
        actor=ctx.require_actor(),
    )
    return emit_invoice(ctx, invoice.number)


def handle_write_offs(ctx: CliContext, args: argparse.Namespace) -> int:
    written = write_off_rules.write_offs_for(ctx.database, args.number)
    ctx.emit(
        [collection_render.write_off_payload(write_off) for write_off in written],
        collection_render.write_offs_text(written),
    )
    return 0


def handle_allocate(ctx: CliContext, args: argparse.Namespace) -> int:
    allocations = payments.allocate_payment(
        ctx.database,
        ctx.clock,
        funder_reference=args.funder,
        amount_cents=args.amount,
        actor=ctx.require_actor(),
        method=args.method,
        received_on=args.on,
        reference=args.reference,
    )
    total = sum(allocation.amount_cents for allocation in allocations)
    ctx.emit(
        [
            {
                "number": allocation.number,
                "amount_cents": allocation.amount_cents,
                "due_on": allocation.due_on.isoformat(),
            }
            for allocation in allocations
        ],
        render.allocations_text(allocations, total),
    )
    return 0


def handle_pay(ctx: CliContext, args: argparse.Namespace) -> int:
    invoice = payments.record_payment(
        ctx.database,
        ctx.clock,
        number=args.number,
        amount_cents=args.amount,
        actor=ctx.require_actor(),
        method=args.method,
        received_on=args.on,
        reference=args.reference,
    )
    return emit_invoice(ctx, invoice.number)


def handle_void(ctx: CliContext, args: argparse.Namespace) -> int:
    invoice = payments.void_invoice(
        ctx.database,
        ctx.clock,
        number=args.number,
        actor=ctx.require_actor(),
        reason=args.reason,
    )
    return emit_invoice(ctx, invoice.number)


def handle_reminders(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = reminders.reminders_for(ctx.database, args.number)
    ctx.emit(
        [
            {
                "sent_on": row.sent_on.isoformat(),
                "channel": str(row.channel),
                "note": row.note,
                "by": row.created_by,
            }
            for row in rows
        ],
        render.reminders_text(rows),
    )
    return 0


def emit_invoice(ctx: CliContext, number: str) -> int:
    invoice = billing_store.find_invoice(ctx.database, number)
    if invoice is None:
        raise InputError("no invoice with that number", context={"number": number})
    terms = pricing.for_invoice(ctx.database, invoice.id)
    lines = billing_store.lines_for(ctx.database, invoice.id)
    payments = payment_store.payments_for(ctx.database, invoice.id)
    disputed = billing_store.open_disputed(ctx.database, invoice.id)
    written_off = write_off_store.total(ctx.database, invoice.id)
    refunded = refund_store.total(ctx.database, invoice.id)
    carried = ledger.carried_reductions(ctx.database, invoice.id).get(invoice.id, 0)
    due = billing_store.outstanding(ctx.database, invoice.id, carried=carried)
    ctx.emit(
        render.invoice_payload(
            invoice,
            lines,
            payments,
            disputed_cents=disputed,
            due_cents=due,
            written_off_cents=written_off,
            refunded_cents=refunded,
            carried_cents=carried,
            terms=terms,
        ),
        render.invoice_text(
            invoice,
            lines,
            payments,
            agency_name(ctx.database),
            disputed_cents=disputed,
            due_cents=due,
            written_off_cents=written_off,
            refunded_cents=refunded,
            carried_cents=carried,
            terms=terms,
        ),
    )
    return 0


def add_history_parser(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    history = actions.add_parser("history", help="everything that moved an invoice's balance")
    history.add_argument("number")
    history.add_argument("--csv", action="store_true", help="print the history as CSV")
    common.add_json(history)
    history.set_defaults(handler=handle_history)


def handle_history(ctx: CliContext, args: argparse.Namespace) -> int:
    lines = invoice_history.invoice_history(ctx.database, args.number)
    payload = [{**asdict(line), "on": line.on.isoformat()} for line in lines]
    text = (
        history_render.history_csv(lines)
        if args.csv
        else history_render.history_text(args.number, lines)
    )
    ctx.emit(payload, text)
    return 0
