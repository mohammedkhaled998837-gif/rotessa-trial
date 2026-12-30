"""What each contract's terms are, as a table and as a file."""

from __future__ import annotations

from rotessa.cli.render.base import listing, money, percent
from rotessa.cli.render.collection import csv_text
from rotessa.domain.contract_terms import ContractBook


def _hours(minutes: int | None) -> str:
    """Minutes as hours and minutes, or a dash when the contract funds no fixed week."""
    if minutes is None:
        return "-"
    return f"{minutes // 60}.{minutes % 60:02d}"


def contract_terms_text(report: ContractBook) -> str:
    """Each contract's rate, week, terms and limits."""
    body = listing(
        report.rows,
        "No contracts on the books.",
        ["Contract", "Status", "Rate", "Funded", "Terms", "Kept", "Arrears"],
        lambda row: [
            f"{row.funder_name} ({row.funder_reference})",
            row.status,
            money(row.hourly_rate_cents),
            _hours(row.funded_minutes_per_week),
            f"{row.payment_terms_days} days",
            percent(row.retained_bp),
            "-" if not row.arrears_limit_cents else money(row.arrears_limit_cents),
        ],
    )
    return (
        f"{body}\n  {len(report.rows)} contracts, "
        f"{money(report.weekly_value_cents)} of funded week across the ones with a fixed week"
    )


def contract_terms_csv(report: ContractBook) -> str:
    """The same rows as a file, one contract each."""
    return csv_text(
        [
            "funder_reference",
            "funder_name",
            "status",
            "hourly_rate_cents",
            "funded_minutes_per_week",
            "payment_terms_days",
            "retained_bp",
            "arrears_limit_cents",
            "weekly_value_cents",
        ],
        [
            [
                row.funder_reference,
                row.funder_name,
                row.status,
                str(row.hourly_rate_cents),
                "" if row.funded_minutes_per_week is None else str(row.funded_minutes_per_week),
                str(row.payment_terms_days),
                str(row.retained_bp),
                str(row.arrears_limit_cents),
                "" if row.weekly_value_cents is None else str(row.weekly_value_cents),
            ]
            for row in report.rows
        ],
    )
