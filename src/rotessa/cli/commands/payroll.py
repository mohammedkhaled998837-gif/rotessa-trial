"""Commands for paying carers: the run, the payout, the variance and the void.

Pay is its own area of the tool and its own module: a funder's invoice and a
carer's pay share the minutes that were worked and nothing else, and keeping them
in one file made that file the largest in the CLI.
"""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.context import CliContext
from rotessa.domain import payroll
from rotessa.errors import InputError
from rotessa.store import carers as carer_store


def register(subparsers: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    pay = subparsers.add_parser("pay", help="carer pay runs")
    actions = pay.add_subparsers(dest="command", required=True)

    run = actions.add_parser("run", help="create pay lines for a period")
    run.add_argument("--from", dest="start", required=True, type=common.iso_date)
    run.add_argument("--to", dest="end", required=True, type=common.iso_date)
    common.add_write_flags(run)
    run.set_defaults(handler=handle_pay_run)

    paid = actions.add_parser("paid", help="record that the run was paid out")
    paid.add_argument("--from", dest="start", required=True, type=common.iso_date)
    paid.add_argument("--to", dest="end", required=True, type=common.iso_date)
    paid.add_argument("--on", dest="paid_on", type=common.iso_date)
    paid.add_argument("--reference", default="")
    common.add_write_flags(paid)
    paid.set_defaults(handler=handle_pay_paid)

    variance = actions.add_parser(
        "variance", help="where a pay run no longer matches the visits behind it"
    )
    variance.add_argument("--from", dest="start", required=True, type=common.iso_date)
    variance.add_argument("--to", dest="end", required=True, type=common.iso_date)
    variance.add_argument("--carer", metavar="REF", help="only this carer's line")
    common.add_json(variance)
    variance.set_defaults(handler=handle_pay_variance)

    void = actions.add_parser("void", help="withdraw a pay run so it can be redone")
    void.add_argument("--from", dest="start", required=True, type=common.iso_date)
    void.add_argument("--to", dest="end", required=True, type=common.iso_date)
    void.add_argument("--reason", required=True)
    common.add_write_flags(void)
    void.set_defaults(handler=handle_pay_void)


def handle_pay_variance(ctx: CliContext, args: argparse.Namespace) -> int:
    rows = payroll.variance(ctx.database, period_start=args.start, period_end=args.end)
    if args.carer:
        carer = carer_store.find(ctx.database, args.carer)
        if carer is None:
            raise InputError("no carer with that reference", context={"reference": args.carer})
        rows = [row for row in rows if row.carer_reference == carer.reference]
    ctx.emit(
        [
            {
                "carer": row.carer_reference,
                "paid_minutes": row.paid_minutes,
                "delivered_minutes": row.delivered_minutes,
                "paid_cents": row.paid_cents,
                "owed_cents": row.owed_cents,
                "minutes_difference": row.minutes_difference,
                "cents_difference": row.cents_difference,
            }
            for row in rows
        ],
        render.pay_variance_text(rows),
    )
    return 0 if not rows else 1


def handle_pay_void(ctx: CliContext, args: argparse.Namespace) -> int:
    withdrawn = payroll.void_run(
        ctx.database,
        ctx.clock,
        period_start=args.start,
        period_end=args.end,
        reason=args.reason,
        actor=ctx.require_actor(),
    )
    ctx.emit(
        {"voided_lines": withdrawn, "period": f"{args.start.isoformat()}..{args.end.isoformat()}"},
        f"voided {withdrawn} pay line(s); the period can be run again",
    )
    return 0


def handle_pay_run(ctx: CliContext, args: argparse.Namespace) -> int:
    lines = payroll.run_pay(
        ctx.database,
        ctx.clock,
        period_start=args.start,
        period_end=args.end,
        actor=ctx.require_actor(),
    )
    references = {carer.id: carer.reference for carer in carer_store.list_carers(ctx.database)}
    ctx.emit(
        [render.pay_line_payload(line) for line in lines],
        render.pay_lines_text(lines, references),
    )
    return 0


def handle_pay_paid(ctx: CliContext, args: argparse.Namespace) -> int:
    count = payroll.mark_paid(
        ctx.database,
        ctx.clock,
        period_start=args.start,
        period_end=args.end,
        paid_on=args.paid_on,
        reference=args.reference,
        actor=ctx.require_actor(),
    )
    payload = {
        "from": args.start.isoformat(),
        "to": args.end.isoformat(),
        "lines_paid": count,
        "reference": args.reference,
    }
    period = f"{args.start.isoformat()}..{args.end.isoformat()}"
    ctx.emit(payload, f"{count} pay line(s) recorded as paid for {period}")
    return 0
