"""Handlers for the money reports read on another axis.

They live apart from the commands that own the report, because those modules have
reached the size this repository allows a file to hold, and a handler is a small
thing to give a home of its own.
"""

from __future__ import annotations

import argparse

from rotessa.cli.context import CliContext
from rotessa.cli.render import money_groups as groups_render
from rotessa.cli.render import money_views as view_render
from rotessa.domain import debt_movement as money_views_ledger
from rotessa.domain import money_figures, money_groups, money_views


def handle_cash_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.cash_by_month(ctx.database, start=args.start, end=args.end)
    totals = {
        "invoiced_cents": sum(row.invoiced_cents for row in rows),
        "received_cents": sum(row.received_cents for row in rows),
        "refunded_cents": sum(row.refunded_cents for row in rows),
        "net_cents": sum(row.net_cents for row in rows),
    }
    payload = {
        "months": [
            {
                "month": row.month_start.isoformat()[:7],
                "invoiced_cents": row.invoiced_cents,
                "received_cents": row.received_cents,
                "refunded_cents": row.refunded_cents,
                "net_cents": row.net_cents,
            }
            for row in rows
        ],
        **totals,
    }
    text = (
        view_render.cash_month_csv(rows) if args.csv else view_render.cash_month_text(rows, totals)
    )
    ctx.emit(payload, text)
    return 0


def _emit_funders(
    ctx: CliContext,
    args: argparse.Namespace,
    rows: list[money_groups.FunderTotal],
    what: str,
) -> int:
    """The three per-funder views emit the same shape, so they emit it from here."""
    ctx.emit(
        [
            {"funder": row.funder_reference, "lines": row.lines, "amount_cents": row.amount_cents}
            for row in rows
        ],
        groups_render.funder_totals_csv(rows)
        if args.csv
        else groups_render.funder_totals_text(rows, what),
    )
    return 0


def handle_instalments_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    return _emit_funders(
        ctx, args, money_views.instalments_by_funder(ctx.database, as_of=as_of), "due"
    )


def handle_refunds_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.refunds_by_funder(ctx.database, start=args.start, end=args.end)
    return _emit_funders(ctx, args, rows, "refunded")


def handle_write_offs_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.write_offs_by_funder(ctx.database, start=args.start, end=args.end)
    return _emit_funders(ctx, args, rows, "written off")


def handle_credits(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_funder:
        rows = money_views.credits_by_funder(ctx.database, start=args.start, end=args.end)
        return _emit_funders(ctx, args, rows, "credited")
    if args.by_month:
        months = money_views.credits_by_month(ctx.database, start=args.start, end=args.end)
        ctx.emit(
            [
                {
                    "month": row.month_start.isoformat()[:7],
                    "lines": row.lines,
                    "amount_cents": row.amount_cents,
                }
                for row in months
            ],
            view_render.month_totals_csv(months)
            if args.csv
            else view_render.month_totals_text(months, "credited"),
        )
        return 0
    reasons = money_views.credits_by_reason(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {"reason": row.reason, "lines": row.lines, "amount_cents": row.amount_cents}
            for row in reasons
        ],
        groups_render.reason_totals_csv(reasons)
        if args.csv
        else groups_render.reason_totals_text(reasons, "credited"),
    )
    return 0


def _emit_months(
    ctx: CliContext,
    args: argparse.Namespace,
    rows: list[money_groups.MonthTotal],
    what: str,
) -> int:
    """The month views emit the same shape, so they emit it from here."""
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "lines": row.lines,
                "amount_cents": row.amount_cents,
            }
            for row in rows
        ],
        view_render.month_totals_csv(rows)
        if args.csv
        else view_render.month_totals_text(rows, what),
    )
    return 0


def handle_write_offs_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.write_offs_by_month(ctx.database, start=args.start, end=args.end)
    return _emit_months(ctx, args, rows, "written off")


def handle_refunds_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.refunds_by_month(ctx.database, start=args.start, end=args.end)
    return _emit_months(ctx, args, rows, "refunded")


def handle_cash_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.cash_by_funder(ctx.database, start=args.start, end=args.end)
    return _emit_funders(ctx, args, rows, "received")


def handle_expected_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.expected_by_month(
        ctx.database, start=args.start, end=args.end, funder_reference=args.funder
    )
    return _emit_months(ctx, args, rows, "expected")


def handle_instalments_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    return _emit_months(
        ctx, args, money_views.instalments_by_month(ctx.database, as_of=as_of), "due"
    )


def handle_disputes_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = money_views.disputes_by_funder(ctx.database, as_of=as_of, funder_reference=args.funder)
    return _emit_funders(ctx, args, rows, "held in disputes")


def handle_interest_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = money_views.interest_by_funder(
        ctx.database, as_of=as_of, rate_bp=args.rate, funder_reference=args.funder
    )
    return _emit_funders(ctx, args, rows, "accrued")


def handle_debt_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views_ledger.balances_by_funder(
        ctx.database, as_of=args.end, funder_reference=args.funder
    )
    total = sum(row.balance_cents for row in rows)
    ctx.emit(
        [{"funder": row.funder_reference, "balance_cents": row.balance_cents} for row in rows],
        view_render.funder_balances_csv(rows)
        if args.csv
        else view_render.funder_balances_text(rows, total),
    )
    return 0


def handle_unfunded_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.unfunded_by_month(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "invoices": row.lines,
                "minutes": row.amount_cents,
            }
            for row in rows
        ],
        view_render.month_minutes_csv(rows) if args.csv else view_render.month_minutes_text(rows),
    )
    return 0 if not rows else 1


def handle_chases_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = money_views.chases_by_month(
        ctx.database, as_of=as_of, quiet_days=args.quiet_days, funder_reference=args.funder
    )
    return _emit_months(ctx, args, rows, "to chase")


def handle_retention_by_funder(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = money_views.retention_by_funder(ctx.database, as_of=as_of, funder_reference=args.funder)
    return _emit_funders(ctx, args, rows, "held")


def handle_disputes_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = money_views.disputes_by_month(ctx.database, as_of=as_of, funder_reference=args.funder)
    return _emit_months(ctx, args, rows, "held in disputes")


def handle_collection_rate(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        return handle_collection_rate_by_month(ctx, args)
    rows = money_figures.collection_rate(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "invoices": row.invoices,
                "invoiced_cents": row.invoiced_cents,
                "collected_cents": row.collected_cents,
                "rate_bp": row.rate_bp,
            }
            for row in rows
        ],
        view_render.collection_rate_csv(rows)
        if args.csv
        else view_render.collection_rate_text(rows),
    )
    return 0


def handle_cash_gap(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_figures.cash_gap(ctx.database, start=args.start, end=args.end)
    total = sum(row.gap_cents for row in rows)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "invoiced_cents": row.invoiced_cents,
                "received_cents": row.received_cents,
                "gap_cents": row.gap_cents,
            }
            for row in rows
        ],
        view_render.cash_gap_csv(rows) if args.csv else view_render.cash_gap_text(rows, total),
    )
    return 0


def handle_collection_rate_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_figures.collection_rate_by_month(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "month": row.funder_reference,
                "invoices": row.invoices,
                "invoiced_cents": row.invoiced_cents,
                "collected_cents": row.collected_cents,
                "rate_bp": row.rate_bp,
            }
            for row in rows
        ],
        view_render.collection_rate_csv(rows)
        if args.csv
        else view_render.collection_rate_text(rows),
    )
    return 0


def handle_retention_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_views.retention_by_month(
        ctx.database, start=args.start, end=args.end, funder_reference=args.funder
    )
    return _emit_months(ctx, args, rows, "retained")


def handle_interest_by_month(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = money_views.interest_by_month(
        ctx.database, as_of=as_of, rate_bp=args.rate, funder_reference=args.funder
    )
    return _emit_months(ctx, args, rows, "accrued")


def handle_margin(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = money_figures.margin_by_month(ctx.database, start=args.start, end=args.end)
    total = sum(row.margin_cents for row in rows)
    ctx.emit(
        [
            {
                "month": row.month_start.isoformat()[:7],
                "revenue_cents": row.revenue_cents,
                "cost_cents": row.cost_cents,
                "margin_cents": row.margin_cents,
                "margin_bp": row.margin_bp,
            }
            for row in rows
        ],
        view_render.margin_csv(rows) if args.csv else view_render.margin_text(rows, total),
    )
    return 0


def handle_bad_debt(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or args.end
    if args.by_funder:
        rows = money_figures.exposure_by_funder(
            ctx.database, start=args.start, end=args.end, as_of=as_of
        )
        total = sum(row.exposure_cents for row in rows)
        ctx.emit(
            [
                {
                    "funder": row.funder_reference,
                    "written_off_cents": row.written_off_cents,
                    "disputed_cents": row.disputed_cents,
                    "overdue_cents": row.overdue_cents,
                    "exposure_cents": row.exposure_cents,
                }
                for row in rows
            ],
            view_render.exposure_by_funder_csv(rows)
            if args.csv
            else view_render.exposure_by_funder_text(rows, total),
        )
        return 0
    exposure = money_figures.bad_debt(ctx.database, start=args.start, end=args.end, as_of=as_of)
    ctx.emit(
        {
            "billed_cents": exposure.billed_cents,
            "written_off_cents": exposure.written_off_cents,
            "disputed_cents": exposure.disputed_cents,
            "overdue_cents": exposure.overdue_cents,
            "exposure_cents": exposure.exposure_cents,
            "share_bp": exposure.share_bp,
        },
        view_render.bad_debt_csv(exposure) if args.csv else view_render.bad_debt_text(exposure),
    )
    return 0
