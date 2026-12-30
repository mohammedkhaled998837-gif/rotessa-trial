"""The money side of reporting: what is late, and what a funder is querying.

Operational reporting and money reporting answer different questions at different
moments of the month, and the money ones read invoices rather than visits. They
register themselves into the same ``report`` group, so the command surface is
unchanged.
"""

from __future__ import annotations

import argparse

from rotessa.cli import render
from rotessa.cli.commands import common
from rotessa.cli.commands import payment_behaviour as payment_behaviour_command
from rotessa.cli.commands.carer_cost import handle_carer_cost
from rotessa.cli.commands.cash import (
    handle_ageing,
    handle_cash,
    handle_dso,
    handle_expected_cash,
    handle_retention,
)
from rotessa.cli.commands.collection import (
    handle_chases,
    handle_instalments_due,
    handle_interest,
    handle_provision,
    handle_refunds_period,
    handle_write_offs,
)
from rotessa.cli.commands.concentration import handle_concentration
from rotessa.cli.commands.dispute_outcomes import handle_dispute_outcomes
from rotessa.cli.commands.invoice_lag import handle_invoice_lag
from rotessa.cli.commands.money_views import (
    handle_bad_debt,
    handle_cash_gap,
    handle_collection_rate,
    handle_credits,
    handle_debt_by_funder,
    handle_margin,
    handle_unfunded_by_month,
)
from rotessa.cli.commands.rate_gap import handle_rate_gap
from rotessa.cli.commands.unit_cost import handle_unit_cost
from rotessa.cli.context import CliContext
from rotessa.cli.render import ledger as ledger_render
from rotessa.cli.render import money_csv
from rotessa.cli.render import money_groups as money_groups_render
from rotessa.domain import debt_movement, money_groups, money_reports


def register(actions: argparse._SubParsersAction[argparse.ArgumentParser]) -> None:
    ageing = actions.add_parser("ageing", help="unpaid invoices by lateness")
    ageing.add_argument("--as-of", type=common.iso_date)
    ageing.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    ageing.add_argument("--csv", action="store_true", help="print the table as CSV")
    ageing.add_argument("--by-funder", action="store_true", help="add the debt up per funder")
    common.add_json(ageing)
    ageing.set_defaults(handler=handle_ageing)
    disputes_open = actions.add_parser(
        "disputes", help="disputes still waiting on the funder, oldest first"
    )
    disputes_open.add_argument("--as-of", type=common.iso_date)
    disputes_open.add_argument("--funder", metavar="REF", help="only this funder's arguments")
    disputes_open.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(disputes_open)
    disputes_open.set_defaults(handler=handle_disputes_open)
    cash = actions.add_parser("cash", help="money in and out, week by week")
    cash.add_argument("--from", dest="start", required=True, type=common.iso_date)
    cash.add_argument("--to", dest="end", required=True, type=common.iso_date)
    cash.add_argument("--csv", action="store_true", help="print the table as CSV")
    cash.add_argument("--by-month", action="store_true", help="group the cash view by month")
    cash.add_argument("--by-funder", action="store_true", help="add the money received per funder")
    common.add_json(cash)
    cash.set_defaults(handler=handle_cash)
    expected = actions.add_parser("expected-cash", help="what should arrive, week by week")
    expected.add_argument("--from", dest="start", required=True, type=common.iso_date)
    expected.add_argument("--to", dest="end", required=True, type=common.iso_date)
    expected.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    expected.add_argument("--csv", action="store_true", help="print the table as CSV")
    expected.add_argument("--by-funder", action="store_true", help="add the forecast up per funder")
    expected.add_argument("--by-month", action="store_true", help="group the forecast by month")
    common.add_json(expected)
    expected.set_defaults(handler=handle_expected_cash)
    retention = actions.add_parser("retention", help="what funders are holding back")
    retention.add_argument("--from", dest="start", required=True, type=common.iso_date)
    retention.add_argument("--to", dest="end", required=True, type=common.iso_date)
    retention.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    retention.add_argument("--by-funder", action="store_true", help="sum the retention per funder")
    retention.add_argument("--csv", action="store_true", help="print the table as CSV")
    retention.add_argument("--by-month", action="store_true", help="group the retention by month")
    common.add_json(retention)
    retention.set_defaults(handler=handle_retention)
    provision = actions.add_parser(
        "provision", help="what the late money is expected to lose, band by band"
    )
    provision.add_argument("--as-of", type=common.iso_date)
    provision.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    provision.add_argument("--csv", action="store_true", help="print the table as CSV")
    provision.add_argument(
        "--by-funder", action="store_true", help="add the provision up per funder"
    )
    provision.add_argument("--rate-1-30", type=common.rate_bp, default=0, metavar="PERCENT")
    provision.add_argument("--rate-31-60", type=common.rate_bp, default=5, metavar="PERCENT")
    provision.add_argument("--rate-61-90", type=common.rate_bp, default=20, metavar="PERCENT")
    provision.add_argument("--rate-over-90", type=common.rate_bp, default=50, metavar="PERCENT")
    common.add_json(provision)
    provision.set_defaults(handler=handle_provision)
    credited = actions.add_parser("credits", help="claims reduced in a period, and why")
    credited.add_argument("--from", dest="start", required=True, type=common.iso_date)
    credited.add_argument("--to", dest="end", required=True, type=common.iso_date)
    credited.add_argument("--by-month", action="store_true", help="group the credits by month")
    credited.add_argument("--by-funder", action="store_true", help="add the credits up per funder")
    credited.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(credited)
    credited.set_defaults(handler=handle_credits)
    refunded = actions.add_parser("refunds", help="money sent back in a period")
    refunded.add_argument("--from", dest="start", required=True, type=common.iso_date)
    refunded.add_argument("--to", dest="end", required=True, type=common.iso_date)
    refunded.add_argument("--csv", action="store_true", help="print the table as CSV")
    refunded.add_argument("--by-reason", action="store_true", help="add the refunds up by reason")
    refunded.add_argument("--by-funder", action="store_true", help="add the refunds up per funder")
    refunded.add_argument("--by-month", action="store_true", help="group the refunds by month")
    common.add_json(refunded)
    refunded.set_defaults(handler=handle_refunds_period)
    due_now = actions.add_parser("instalments", help="instalments due by a date")
    due_now.add_argument("--as-of", type=common.iso_date)
    due_now.add_argument("--csv", action="store_true", help="print the table as CSV")
    due_now.add_argument(
        "--by-funder", action="store_true", help="add the instalments up per funder"
    )
    due_now.add_argument("--by-month", action="store_true", help="group the instalments by month")
    common.add_json(due_now)
    due_now.set_defaults(handler=handle_instalments_due)
    interest = actions.add_parser("interest", help="interest accrued on late invoices")
    interest.add_argument("--as-of", type=common.iso_date)
    interest.add_argument(
        "--rate",
        required=True,
        type=common.rate_bp,
        metavar="PERCENT",
        help="annual rate, such as 8 or 8.25",
    )
    interest.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    interest.add_argument("--by-funder", action="store_true", help="add the interest up per funder")
    interest.add_argument("--by-month", action="store_true", help="group the interest by month due")
    interest.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(interest)
    interest.set_defaults(handler=handle_interest)
    collected = actions.add_parser(
        "collection-rate", help="how much of a period's billing has been collected"
    )
    collected.add_argument("--from", dest="start", required=True, type=common.iso_date)
    collected.add_argument("--to", dest="end", required=True, type=common.iso_date)
    collected.add_argument("--csv", action="store_true", help="print the table as CSV")
    collected.add_argument("--by-month", action="store_true", help="read the rate month by month")
    common.add_json(collected)
    collected.set_defaults(handler=handle_collection_rate)
    gap = actions.add_parser("cash-gap", help="billing against collection, month by month")
    gap.add_argument("--from", dest="start", required=True, type=common.iso_date)
    gap.add_argument("--to", dest="end", required=True, type=common.iso_date)
    gap.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(gap)
    gap.set_defaults(handler=handle_cash_gap)
    margin = actions.add_parser("margin", help="billing against the pay it took, month by month")
    margin.add_argument("--from", dest="start", required=True, type=common.iso_date)
    margin.add_argument("--to", dest="end", required=True, type=common.iso_date)
    margin.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(margin)
    margin.set_defaults(handler=handle_margin)
    exposure = actions.add_parser(
        "bad-debt", help="what could still fail to arrive, against the billing it came from"
    )
    exposure.add_argument("--from", dest="start", required=True, type=common.iso_date)
    exposure.add_argument("--to", dest="end", required=True, type=common.iso_date)
    exposure.add_argument("--as-of", type=common.iso_date)
    exposure.add_argument("--csv", action="store_true", help="print the lines as CSV")
    exposure.add_argument("--by-funder", action="store_true", help="split the exposure per funder")
    common.add_json(exposure)
    exposure.set_defaults(handler=handle_bad_debt)
    concentrated = actions.add_parser(
        "concentration", help="how much of the billing each funder carries"
    )
    concentrated.add_argument("--from", dest="start", required=True, type=common.iso_date)
    concentrated.add_argument("--to", dest="end", required=True, type=common.iso_date)
    concentrated.add_argument("--csv", action="store_true", help="print the table as CSV")
    concentrated.add_argument(
        "--by-month", action="store_true", help="read the shares month by month"
    )
    common.add_json(concentrated)
    concentrated.set_defaults(handler=handle_concentration)
    outcomes = actions.add_parser(
        "dispute-outcomes", help="the disputes a period settled, and how they ended"
    )
    outcomes.add_argument("--from", dest="start", required=True, type=common.iso_date)
    outcomes.add_argument("--to", dest="end", required=True, type=common.iso_date)
    outcomes.add_argument("--funder", metavar="REF", help="only this funder's arguments")
    outcomes.add_argument("--csv", action="store_true", help="print the table as CSV")
    outcomes.add_argument(
        "--by-funder", action="store_true", help="split the settlements per funder"
    )
    common.add_json(outcomes)
    outcomes.set_defaults(handler=handle_dispute_outcomes)
    hour = actions.add_parser("unit-cost", help="what an hour of delivered care costs")
    hour.add_argument("--from", dest="start", required=True, type=common.iso_date)
    hour.add_argument("--to", dest="end", required=True, type=common.iso_date)
    hour.add_argument("--csv", action="store_true", help="print the table as CSV")
    hour.add_argument("--by-month", action="store_true", help="read the cost month by month")
    common.add_json(hour)
    hour.set_defaults(handler=handle_unit_cost)
    thin = actions.add_parser(
        "rate-gap", help="what each contract pays an hour against what an hour costs"
    )
    thin.add_argument("--from", dest="start", required=True, type=common.iso_date)
    thin.add_argument("--to", dest="end", required=True, type=common.iso_date)
    thin.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(thin)
    thin.set_defaults(handler=handle_rate_gap)
    lag = actions.add_parser("invoice-lag", help="how long a period waits to be billed")
    lag.add_argument("--from", dest="start", required=True, type=common.iso_date)
    lag.add_argument("--to", dest="end", required=True, type=common.iso_date)
    lag.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(lag)
    lag.set_defaults(handler=handle_invoice_lag)
    payment_behaviour_command.register(actions)
    dearer = actions.add_parser(
        "carer-cost", help="what each carer costs an hour of delivered care"
    )
    dearer.add_argument("--from", dest="start", required=True, type=common.iso_date)
    dearer.add_argument("--to", dest="end", required=True, type=common.iso_date)
    dearer.add_argument("--csv", action="store_true", help="print the table as CSV")
    common.add_json(dearer)
    dearer.set_defaults(handler=handle_carer_cost)
    chases = actions.add_parser("chases", help="late invoices nobody has chased")
    chases.add_argument("--as-of", type=common.iso_date)
    chases.add_argument("--quiet-days", type=int, default=14, metavar="DAYS")
    chases.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    chases.add_argument("--csv", action="store_true", help="print the table as CSV")
    chases.add_argument("--by-funder", action="store_true", help="add the chases up per funder")
    chases.add_argument("--by-month", action="store_true", help="group the chases by the month due")
    common.add_json(chases)
    chases.set_defaults(handler=handle_chases)
    dso = actions.add_parser("dso", help="how long each funder takes to pay")
    dso.add_argument("--from", dest="start", required=True, type=common.iso_date)
    dso.add_argument("--to", dest="end", required=True, type=common.iso_date)
    dso.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    dso.add_argument("--csv", action="store_true", help="print the table as CSV")
    dso.add_argument("--by-month", action="store_true", help="group the days to pay by month")
    common.add_json(dso)
    dso.set_defaults(handler=handle_dso)
    written = actions.add_parser("write-offs", help="balances given up on in a period")
    written.add_argument("--from", dest="start", required=True, type=common.iso_date)
    written.add_argument("--to", dest="end", required=True, type=common.iso_date)
    written.add_argument("--csv", action="store_true", help="print the table as CSV")
    written.add_argument("--by-reason", action="store_true", help="add the write-offs up by reason")
    written.add_argument(
        "--by-funder", action="store_true", help="add the write-offs up per funder"
    )
    written.add_argument("--by-month", action="store_true", help="group the write-offs by month")
    common.add_json(written)
    written.set_defaults(handler=handle_write_offs)
    movement = actions.add_parser(
        "debt-movement", help="the balance rolled forward, month by month"
    )
    movement.add_argument("--from", dest="start", required=True, type=common.iso_date)
    movement.add_argument("--to", dest="end", required=True, type=common.iso_date)
    movement.add_argument("--funder", metavar="REF", help="only this funder's invoices")
    movement.add_argument("--csv", action="store_true", help="print the table as CSV")
    movement.add_argument("--by-funder", action="store_true", help="split the balance per funder")
    common.add_json(movement)
    movement.set_defaults(handler=handle_debt_movement)
    unfunded = actions.add_parser("unfunded", help="minutes delivered beyond each funder's cap")
    unfunded.add_argument("--from", dest="start", required=True, type=common.iso_date)
    unfunded.add_argument("--to", dest="end", required=True, type=common.iso_date)
    unfunded.add_argument("--csv", action="store_true", help="print the table as CSV")
    unfunded.add_argument("--by-client", action="store_true", help="add the minutes up per client")
    unfunded.add_argument("--by-month", action="store_true", help="group the minutes by month")
    common.add_json(unfunded)
    unfunded.set_defaults(handler=handle_unfunded)


def handle_disputes_open(ctx: CliContext, args: argparse.Namespace) -> int:
    as_of = args.as_of or ctx.clock.today()
    rows = money_reports.open_disputes(ctx.database, as_of=as_of, funder_reference=args.funder)
    ctx.emit(
        [
            {
                "invoice": row.invoice_number,
                "funder": row.funder_reference,
                "amount_cents": row.amount_cents,
                "opened_on": row.opened_on.isoformat(),
                "days_open": row.days_open,
                "reason": row.reason,
            }
            for row in rows
        ],
        money_csv.disputes_csv(rows) if args.csv else render.open_disputes_text(rows),
    )
    return 0 if not rows else 1


def handle_unfunded(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_month:
        return handle_unfunded_by_month(ctx, args)
    if args.by_client:
        clients = money_groups.unfunded_by_client(ctx.database, start=args.start, end=args.end)
        minutes = sum(row.minutes for row in clients)
        ctx.emit(
            [
                {
                    "client": row.client_reference,
                    "invoices": row.invoices,
                    "minutes": row.minutes,
                }
                for row in clients
            ],
            money_groups_render.client_minutes_csv(clients)
            if args.csv
            else money_groups_render.client_minutes_text(clients, minutes),
        )
        return 0 if not clients else 1
    rows = money_reports.unfunded_by_funder(ctx.database, start=args.start, end=args.end)
    ctx.emit(
        [
            {
                "funder": row.funder_reference,
                "minutes": row.minutes,
                "invoices": row.invoices,
            }
            for row in rows
        ],
        money_csv.unfunded_csv(rows) if args.csv else render.unfunded_text(rows),
    )
    return 0 if not rows else 1


def handle_debt_movement(ctx: CliContext, args: argparse.Namespace) -> int:
    if args.by_funder:
        return handle_debt_by_funder(ctx, args)
    months = debt_movement.debt_movement(
        ctx.database, start=args.start, end=args.end, funder_reference=args.funder
    )
    payload = [
        {
            "month": month.month_start.isoformat()[:7],
            "opening_cents": month.opening_cents,
            "invoiced_cents": month.invoiced_cents,
            "credited_cents": month.credited_cents,
            "received_cents": month.received_cents,
            "refunded_cents": month.refunded_cents,
            "written_off_cents": month.written_off_cents,
            "closing_cents": month.closing_cents,
        }
        for month in months
    ]
    text = (
        ledger_render.debt_movement_csv(months)
        if args.csv
        else ledger_render.debt_movement_text(months)
    )
    ctx.emit(payload, text)
    return 0
