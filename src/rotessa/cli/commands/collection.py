"""The commands for the collection reports: chasing, schedules and interest.

They read invoices, payments and reminders and answer the questions a credit
controller asks in order. They live apart from the invoice's own money commands
because they take a date window rather than an invoice number, and because the
reporting module had reached the size this repository allows a file to reach.
"""

from __future__ import annotations

import argparse

from rotessa.cli.commands import money_views as money_views_command
from rotessa.cli.context import CliContext
from rotessa.cli.render import cash as cash_render
from rotessa.cli.render import collection as collection_render
from rotessa.cli.render import money_csv
from rotessa.cli.render import money_groups as money_groups_render
from rotessa.domain import collection_reports, money_groups
from rotessa.domain import instalments as instalment_rules
from rotessa.domain import provision as provision_rules
from rotessa.domain import refunds as refund_rules


def handle_write_offs(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_funder:
        return money_views_command.handle_write_offs_by_funder(ctx, args)
    if args.by_month:
        return money_views_command.handle_write_offs_by_month(ctx, args)
    if args.by_reason:
        reasons = money_groups.write_offs_by_reason(ctx.database, start=args.start, end=args.end)
        ctx.emit(
            [
                {"reason": row.reason, "lines": row.lines, "amount_cents": row.amount_cents}
                for row in reasons
            ],
            money_groups_render.reason_totals_csv(reasons)
            if args.csv
            else money_groups_render.reason_totals_text(reasons, "written off"),
        )
        return 0
    rows = collection_reports.write_offs(ctx.database, start=args.start, end=args.end)
    payload = [
        {
            "invoice": row.invoice_number,
            "funder": row.funder_reference,
            "written_off_on": row.written_off_on.isoformat(),
            "amount_cents": row.amount_cents,
            "reason": row.reason,
            "by": row.created_by,
        }
        for row in rows
    ]
    text = (
        money_csv.write_offs_csv(rows)
        if args.csv
        else collection_render.write_offs_report_text(rows)
    )
    ctx.emit(payload, text)
    return 0


def handle_chases(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    if args.by_month:
        return money_views_command.handle_chases_by_month(ctx, args)
    if args.by_funder:
        funders = money_groups.chases_by_funder(
            ctx.database, as_of=as_of, quiet_days=args.quiet_days, funder_reference=args.funder
        )
        ctx.emit(
            [
                {
                    "funder": row.funder_reference,
                    "lines": row.lines,
                    "amount_cents": row.amount_cents,
                }
                for row in funders
            ],
            money_groups_render.funder_totals_csv(funders)
            if args.csv
            else money_groups_render.funder_totals_text(funders, "to chase"),
        )
        return 0
    rows = collection_reports.chases_due(
        ctx.database, as_of=as_of, quiet_days=args.quiet_days, funder_reference=args.funder
    )
    payload = [
        {
            "invoice": row.invoice_number,
            "funder": row.funder_reference,
            "due_on": row.due_on.isoformat(),
            "due_cents": row.due_cents,
            "last_chased_on": row.last_chased_on.isoformat() if row.last_chased_on else None,
            "days_since_chase": row.days_since_chase,
        }
        for row in rows
    ]
    text = money_csv.chases_csv(rows) if args.csv else collection_render.chases_text(rows)
    ctx.emit(payload, text)
    return 0


def handle_interest(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_funder:
        return money_views_command.handle_interest_by_funder(ctx, args)
    if args.by_month:
        return money_views_command.handle_interest_by_month(ctx, args)
    as_of = args.as_of or ctx.clock.today()
    rows = collection_reports.late_interest(
        ctx.database, as_of=as_of, rate_bp=args.rate, funder_reference=args.funder
    )
    payload = [
        {
            "invoice": row.invoice_number,
            "funder": row.funder_reference,
            "due_on": row.due_on.isoformat(),
            "days_late": row.days_late,
            "due_cents": row.due_cents,
            "interest_cents": row.interest_cents,
        }
        for row in rows
    ]
    text = money_csv.interest_csv(rows) if args.csv else collection_render.interest_text(rows)
    ctx.emit(payload, text)
    return 0


def handle_instalments_due(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_funder:
        return money_views_command.handle_instalments_by_funder(ctx, args)
    if args.by_month:
        return money_views_command.handle_instalments_by_month(ctx, args)
    as_of = args.as_of or ctx.clock.today()
    rows = instalment_rules.due(ctx.database, as_of=as_of)
    payload = [
        {
            "invoice": row.invoice_number,
            "funder": row.funder_reference,
            "sequence": row.sequence,
            "amount_cents": row.amount_cents,
            "due_on": row.due_on.isoformat(),
            "days_overdue": row.days_overdue,
        }
        for row in rows
    ]
    text = (
        money_csv.instalments_csv(rows)
        if args.csv
        else collection_render.instalments_due_text(rows)
    )
    ctx.emit(payload, text)
    return 0


def handle_refunds_period(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_funder:
        return money_views_command.handle_refunds_by_funder(ctx, args)
    if args.by_month:
        return money_views_command.handle_refunds_by_month(ctx, args)
    if args.by_reason:
        reasons = money_groups.refunds_by_reason(ctx.database, start=args.start, end=args.end)
        ctx.emit(
            [
                {"reason": row.reason, "lines": row.lines, "amount_cents": row.amount_cents}
                for row in reasons
            ],
            money_groups_render.reason_totals_csv(reasons)
            if args.csv
            else money_groups_render.reason_totals_text(reasons, "refunded"),
        )
        return 0
    rows = refund_rules.refunds_in_period(ctx.database, start=args.start, end=args.end)
    payload = [
        {
            "invoice": row.invoice_number,
            "funder": row.funder_reference,
            "refunded_on": row.refunded_on.isoformat(),
            "amount_cents": row.amount_cents,
            "reason": row.reason,
            "by": row.created_by,
        }
        for row in rows
    ]
    text = money_csv.refunds_csv(rows) if args.csv else collection_render.refunds_report_text(rows)
    ctx.emit(payload, text)
    return 0


def handle_provision(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rates = (
        args.rate_1_30,
        args.rate_31_60,
        args.rate_61_90,
        args.rate_over_90,
    )
    if args.by_funder:
        funders = provision_rules.provision_by_funder(
            ctx.database, as_of=as_of, rates_bp=rates, funder_reference=args.funder
        )
        ctx.emit(
            [
                {
                    "funder": row.funder_reference,
                    "due_cents": row.due_cents,
                    "provision_cents": row.provision_cents,
                }
                for row in funders
            ],
            cash_render.provision_by_funder_csv(funders)
            if args.csv
            else cash_render.provision_by_funder_text(
                funders, sum(row.provision_cents for row in funders)
            ),
        )
        return 0
    rows = provision_rules.provision(
        ctx.database, as_of=as_of, rates_bp=rates, funder_reference=args.funder
    )
    total = sum(row.provision_cents for row in rows)
    payload = {
        "as_of": as_of.isoformat(),
        "buckets": [
            {
                "label": row.label,
                "due_cents": row.due_cents,
                "rate_bp": row.rate_bp,
                "provision_cents": row.provision_cents,
            }
            for row in rows
        ],
        "total_cents": total,
    }
    text = (
        money_csv.provision_csv(rows) if args.csv else collection_render.provision_text(rows, total)
    )
    ctx.emit(payload, text)
    return 0
