"""How a carer's pay reads: the run, the variance, and what is still unpaid.

Pay formatting sits apart from invoice formatting because the two answer to
different readers - a coordinator checking a run, and a funder's finance team
reading a statement - and because the invoice module had grown past the size the
repository allows a file to reach.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from rotessa.cli.render.base import listing, money
from rotessa.domain.payroll import OpenPayroll, PayVariance, UnpaidRun
from rotessa.store.records import PayLine


def pay_lines_text(records: Sequence[PayLine], references: dict[str, str]) -> str:
    return listing(
        records,
        "No pay lines.",
        ["Carer", "Visits", "Minutes", "Amount"],
        lambda record: [
            references.get(record.carer_id, record.carer_id)
            + (
                f" correction {record.corrected_on} {record.visit_id} at {money(record.rate_cents)}"
                if record.rate_cents is not None
                else ""
            ),
            str(record.visits),
            str(record.minutes),
            money(record.amount_cents),
        ],
    )


def pay_line_payload(record: PayLine) -> dict[str, Any]:
    return {
        **(
            {
                "corrected_on": record.corrected_on.isoformat(),
                "visit_id": record.visit_id,
                "rate_cents": record.rate_cents,
            }
            if record.corrected_on
            else {}
        ),
        "carer_id": record.carer_id,
        "period_start": record.period_start.isoformat(),
        "period_end": record.period_end.isoformat(),
        "visits": record.visits,
        "minutes": record.minutes,
        "amount_cents": record.amount_cents,
    }


def pay_variance_text(rows: Sequence[PayVariance]) -> str:
    return listing(
        rows,
        "Every live pay line still matches the visits behind it.",
        ["Carer", "Paid min", "Delivered", "Paid", "Owed", "Difference"],
        lambda row: [
            row.carer_reference,
            str(row.paid_minutes),
            str(row.delivered_minutes),
            money(row.paid_cents),
            money(row.owed_cents),
            money(row.cents_difference),
        ],
    )


def unpaid_pay_payload(run: UnpaidRun) -> dict[str, Any]:
    """One carer's unpaid period, as a script reads it."""
    return {
        "carer": run.carer_reference,
        "period_start": run.period_start.isoformat(),
        "period_end": run.period_end.isoformat(),
        "minutes": run.minutes,
        "amount_cents": run.amount_cents,
        "days_since_period_end": run.days_since_period_end,
    }


def unpaid_pay_text(report: OpenPayroll) -> str:
    """Show recent open amounts even when no payment needs chasing yet."""
    notices = [
        f"{money(amount)} open, chase from {day.isoformat()}."
        for day, amount in sorted(report.by_chase_date.items())
    ]
    if notices and not report.overdue:
        return "\n".join(notices)
    body = listing(
        report.overdue,
        "Every carer has been paid for every finished period.",
        ["Period", "Carer", "Minutes", "Amount", "Days"],
        lambda run: [
            f"{run.period_start.isoformat()}..{run.period_end.isoformat()}",
            run.carer_reference,
            str(run.minutes),
            money(run.amount_cents),
            str(run.days_since_period_end),
        ],
    )
    return "\n".join([body, *notices])
