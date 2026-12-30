"""The commands for money moving: the weekly cash view and the retention report.

They live beside the collection commands rather than inside them because they answer
what moved rather than what is owed, and because the collection module had reached the
size this repository allows a file to reach.
"""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import money_views as money_views_command
from rotessa.cli.context import CliContext
from rotessa.cli.render import cash as cash_render
from rotessa.cli.render import collection as collection_render
from rotessa.cli.render import money_csv
from rotessa.cli.render import money_groups as money_groups_render
from rotessa.cli.render.billing import decimal_cents
from rotessa.domain import cash as cash_rules
from rotessa.domain import collection_reports, money_groups, money_reports
from rotessa.domain import provision as provision_rules


def handle_retention(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        return money_views_command.handle_retention_by_month(ctx, args)
    lines = provision_rules.retained_lines(
        ctx.database, start=args.start, end=args.end, funder_reference=args.funder
    )
    total = sum(line.retained_cents for line in lines)
    if args.csv:
        ctx.emit(
            {"total_cents": total},
            collection_render.csv_text(
                ["issued", "invoice", "funder", "retained"],
                [
                    [
                        line.issued_on.isoformat(),
                        line.invoice_number,
                        line.funder_reference,
                        decimal_cents(line.retained_cents),
                    ]
                    for line in lines
                ],
            ),
        )
        return 0
    if args.by_funder:
        grouped = provision_rules.retained(
            ctx.database, start=args.start, end=args.end, funder_reference=args.funder
        )
        ctx.emit(
            {
                "funders": [
                    {
                        "funder": row.funder_reference,
                        "invoices": row.invoices,
                        "retained_cents": row.retained_cents,
                    }
                    for row in grouped
                ],
                "total_cents": total,
            },
            cash_render.retention_text(grouped, total),
        )
        return 0
    ctx.emit(
        {
            "invoices": [
                {
                    "invoice": line.invoice_number,
                    "funder": line.funder_reference,
                    "issued_on": line.issued_on.isoformat(),
                    "retained_cents": line.retained_cents,
                }
                for line in lines
            ],
            "total_cents": total,
        },
        cash_render.retention_lines_text(lines, total),
    )
    return 0


def handle_cash(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        return money_views_command.handle_cash_by_month(ctx, args)
    if args.by_funder:
        return money_views_command.handle_cash_by_funder(ctx, args)
    rows = cash_rules.cash_flow(ctx.database, start=args.start, end=args.end)
    totals = {
        "invoiced_cents": sum(row.invoiced_cents for row in rows),
        "received_cents": sum(row.received_cents for row in rows),
        "refunded_cents": sum(row.refunded_cents for row in rows),
        "net_cents": sum(row.net_cents for row in rows),
    }
    payload = {
        "weeks": [
            {
                "week_start": row.week_start.isoformat(),
                "invoiced_cents": row.invoiced_cents,
                "received_cents": row.received_cents,
                "refunded_cents": row.refunded_cents,
                "net_cents": row.net_cents,
            }
            for row in rows
        ],
        **totals,
    }
    text = money_csv.cash_csv(rows) if args.csv else cash_render.cash_text(rows, totals)
    ctx.emit(payload, text)
    return 0


def handle_expected_cash(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        return money_views_command.handle_expected_by_month(ctx, args)
    if args.by_funder:
        funders = money_groups.expected_by_funder(
            ctx.database, start=args.start, end=args.end, funder_reference=args.funder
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
            else money_groups_render.funder_totals_text(funders, "expected"),
        )
        return 0
    rows = cash_rules.expected_in_window(
        ctx.database, start=args.start, end=args.end, funder_reference=args.funder
    )
    total = sum(row.expected_cents for row in rows)
    payload = [
        {
            "week_start": row.week_start.isoformat(),
            "invoices": row.invoices,
            "expected_cents": row.expected_cents,
        }
        for row in rows
    ]
    text = money_csv.expected_cash_csv(rows) if args.csv else cash_render.expected_text(rows, total)
    ctx.emit(payload, text)
    return 0


def handle_ageing(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    if args.by_funder:
        funders = money_reports.ageing_by_funder(
            ctx.database, as_of=as_of, funder_reference=args.funder
        )
        overdue = sum(row.overdue_cents for row in funders)
        payload = [
            {
                "funder": row.funder_reference,
                "invoices": row.invoices,
                "due_cents": row.due_cents,
                "overdue_cents": row.overdue_cents,
                "oldest_days": row.oldest_days,
            }
            for row in funders
        ]
        text = collection_render.ageing_by_funder_text(funders, overdue)
        if args.csv:
            text = money_csv.ageing_by_funder_csv(funders)
        ctx.emit(payload, text)
        return 0 if overdue == 0 else 1
    buckets = money_reports.ageing(ctx.database, as_of=as_of, funder_reference=args.funder)
    text = render.table(
        ["Bucket", "Invoices", "Due"],
        [
            [bucket.label, str(bucket.invoice_count), render.money(bucket.due_cents)]
            for bucket in buckets
        ],
    )
    overdue = sum(bucket.due_cents for bucket in buckets)
    if args.csv:
        ctx.emit(
            [{"label": bucket.label, "due_cents": bucket.due_cents} for bucket in buckets],
            collection_render.csv_text(
                ["bucket", "invoices", "due"],
                [
                    [
                        bucket.label,
                        str(bucket.invoice_count),
                        decimal_cents(bucket.due_cents),
                    ]
                    for bucket in buckets
                ],
            ),
        )
        return 0 if overdue == 0 else 1
    text += f"\n\nTotal overdue: {render.money(overdue)}"
    ctx.emit(
        {
            "buckets": [
                {
                    "label": bucket.label,
                    "invoice_count": bucket.invoice_count,
                    "due_cents": bucket.due_cents,
                }
                for bucket in buckets
            ],
            "overdue_cents": overdue,
        },
        text,
    )
    return 0 if overdue == 0 else 1


def handle_dso(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        months = money_groups.dso_by_month(
            ctx.database, start=args.start, end=args.end, funder_reference=args.funder
        )
        ctx.emit(
            [
                {
                    "month": row.month_start.isoformat()[:7],
                    "invoices": row.invoices,
                    "average_days": row.average_days,
                    "slowest_days": row.slowest_days,
                }
                for row in months
            ],
            money_groups_render.month_days_csv(months)
            if args.csv
            else money_groups_render.month_days_text(months),
        )
        return 0
    rows = collection_reports.days_to_pay(
        ctx.database, start=args.start, end=args.end, funder_reference=args.funder
    )
    payload = [
        {
            "funder": row.funder_reference,
            "invoices": row.invoices,
            "average_days": row.average_days,
            "slowest_days": row.slowest_days,
        }
        for row in rows
    ]
    text = money_csv.dso_csv(rows) if args.csv else collection_render.dso_text(rows)
    ctx.emit(payload, text)
    return 0
