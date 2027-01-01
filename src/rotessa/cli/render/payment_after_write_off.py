"""Payments received after the balance was written off."""

from __future__ import annotations

from rotessa.cli.render.base import money
from rotessa.cli.render.report_table import ReportTable
from rotessa.domain.payment_after_write_off import PaymentAfterWriteOffReport


def payment_after_write_off_table(report: PaymentAfterWriteOffReport) -> ReportTable:
    """By the day the money came in."""
    return ReportTable(
        fields=[
            "payment_id",
            "number",
            "funder_reference",
            "amount_cents",
            "received_on",
            "written_off_on",
            "days_late",
        ],
        rows=[
            (
                row.payment_id,
                row.number,
                row.funder_reference,
                row.amount_cents,
                row.received_on.isoformat(),
                row.written_off_on.isoformat(),
                row.days_late,
            )
            for row in report.rows
        ],
        headings=["Received", "Invoice", "Funder", "Amount", "Written off", "Days later"],
        empty="No money arrives after a balance has been written off.",
        total=(
            f"{report.payments} payments worth {money(report.amount_cents)} arrived after "
            "the balance had been written off"
        ),
        display_rows=[
            [
                row.received_on.isoformat(),
                row.number,
                row.funder_reference,
                money(row.amount_cents),
                row.written_off_on.isoformat(),
                str(row.days_late),
            ]
            for row in report.rows
        ],
    )
