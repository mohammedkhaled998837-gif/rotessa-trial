"""What the late money is expected to lose.

A provision is the figure an agency puts aside because some of what is owed will
not arrive. It is reported rather than posted: an estimate that silently reduced
an invoice would be a write-off nobody decided to make.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

from rotessa.domain import money_reports
from rotessa.domain.parties import require_funder
from rotessa.errors import InputError
from rotessa.money import apply_rate_bp
from rotessa.store import billing as billing_store
from rotessa.store import retention as retention_store
from rotessa.store.database import Database


@dataclass(frozen=True, slots=True)
class ProvisionBucket:
    """What one ageing band is expected to lose, at a stated rate."""

    label: str
    due_cents: int
    rate_bp: int
    provision_cents: int


#: The rates an agency that has not thought about it gets: the older the debt, the
#: less of it is expected to arrive. They are a starting point, not a rule.
DEFAULT_PROVISION_RATES_BP: tuple[int, ...] = (0, 500, 2_000, 5_000)


def checked_rates(rates_bp: tuple[int, ...]) -> tuple[int, ...]:
    """The rates, once they are known to be one per band and within a percentage.

    The band report and the per-funder report apply the same rates to the same
    bands, so the check lives here rather than in either of them: two callers with
    two checks is how one report accepts a rate the other refuses.
    """
    if len(rates_bp) != len(money_reports.AGEING_BUCKETS):
        raise InputError(
            f"a rate is needed for each of the {len(money_reports.AGEING_BUCKETS)} bands",
            context={"field": "rates", "value": str(len(rates_bp))},
        )
    if any(rate < 0 or rate > 10_000 for rate in rates_bp):
        raise InputError(
            "each rate has to be between 0 and 100 percent",
            context={"field": "rates", "value": ",".join(str(rate) for rate in rates_bp)},
        )
    return rates_bp


def provision(
    database: Database,
    *,
    as_of: date,
    rates_bp: tuple[int, ...] = DEFAULT_PROVISION_RATES_BP,
    funder_reference: str | None = None,
) -> list[ProvisionBucket]:
    """The expected loss, band by band, over the ageing report's own bands.

    The bands and their totals come from the ageing report, which is the only
    place that decides what is late, so a provision and a chase list cannot
    disagree about the same debt.
    """
    checked_rates(rates_bp)
    return [
        ProvisionBucket(
            label=bucket.label,
            due_cents=bucket.due_cents,
            rate_bp=rate,
            provision_cents=apply_rate_bp(bucket.due_cents, rate),
        )
        for bucket, rate in zip(
            money_reports.ageing(database, as_of=as_of, funder_reference=funder_reference),
            rates_bp,
            strict=True,
        )
    ]


@dataclass(frozen=True, slots=True)
class RetainedInvoice:
    """What one invoice had held back, and the day it was issued."""

    invoice_number: str
    funder_reference: str
    issued_on: date
    retained_cents: int


@dataclass(frozen=True, slots=True)
class Retained:
    """What one funder is holding back from the invoices in a period."""

    funder_reference: str
    invoices: int
    retained_cents: int


def retained_lines(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[RetainedInvoice]:
    """The retention invoice by invoice, which is what a reconciliation starts from."""
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    wanted = None
    if funder_reference:
        # A funder nobody has must not read as "this funder holds nothing": the desk would take
        # an empty table as an answer. Resolve it, and let the refusal say what is wrong.
        wanted = require_funder(database, funder_reference).reference
    return [
        RetainedInvoice(
            invoice_number=str(row["number"]),
            funder_reference=str(row["funder"]),
            issued_on=date.fromisoformat(str(row["issued_on"])),
            retained_cents=int(str(row["retained_cents"])),
        )
        for row in retention_store.retained_between(database, start=start, end=end)
        if wanted is None or str(row["funder"]) == wanted
    ]


def retained(
    database: Database, *, start: date, end: date, funder_reference: str | None = None
) -> list[Retained]:
    """The retention a funder is sitting on, over the invoices it was sent.

    It is money owed and not yet asked for, so it belongs in a report rather than
    nowhere: a funder holding ten thousand back is a fact about the month, and the
    invoice alone does not say it.
    """
    if end < start:
        raise InputError(
            "the window ends before it starts",
            context={"field": "to", "value": end.isoformat()},
        )
    totals: dict[str, list[int]] = {}
    wanted = None
    if funder_reference:
        # A funder nobody has must not read as "this funder holds nothing": the desk would take
        # an empty table as an answer. Resolve it, and let the refusal say what is wrong.
        wanted = require_funder(database, funder_reference).reference
    for row in retention_store.retained_between(database, start=start, end=end):
        reference = str(row["funder"])
        if wanted is not None and reference != wanted:
            continue
        entry = totals.setdefault(reference, [0, 0])
        entry[0] += 1
        entry[1] += int(str(row["retained_cents"]))
    return [
        Retained(funder_reference=reference, invoices=count, retained_cents=amount)
        for reference, (count, amount) in sorted(totals.items())
    ]


#: How long retention has been held, in the bands a credit controller reads.
RETENTION_BUCKETS: tuple[tuple[str, int, int], ...] = (
    ("0-30 days", 0, 30),
    ("31-60 days", 31, 60),
    ("61-90 days", 61, 90),
    ("91+ days", 91, 100_000),
)


@dataclass(frozen=True, slots=True)
class RetentionBand:
    """The retention held for one length of time, and the invoices it came from."""

    label: str
    invoices: int
    retained_cents: int


def retention_ageing(
    database: Database, *, as_of: date, funder_reference: str | None = None
) -> list[RetentionBand]:
    """Retention by how long it has been held, which is the order to ask for it in.

    ``report retention`` answers what a funder is sitting on over a window of issue
    dates. This asks the other question: of everything still held, how much has been
    held long enough to be worth a letter. The age is measured from the day the
    invoice was issued, which is the day the money should have arrived.
    """
    bands = [
        RetentionBand(label=label, invoices=0, retained_cents=0)
        for label, _, _ in RETENTION_BUCKETS
    ]
    wanted = None
    if funder_reference:
        # A funder nobody has must not read as "this funder holds nothing": the desk would take
        # an empty table as an answer. Resolve it, and let the refusal say what is wrong.
        wanted = require_funder(database, funder_reference).reference
    for row in retention_store.retained_held(database, as_of=as_of):
        reference = str(row["funder"])
        if wanted is not None and reference != wanted:
            continue
        age = (as_of - date.fromisoformat(str(row["issued_on"]))).days
        for index, (_, low, high) in enumerate(RETENTION_BUCKETS):
            if low <= age <= high:
                current = bands[index]
                bands[index] = RetentionBand(
                    label=current.label,
                    invoices=current.invoices + 1,
                    retained_cents=current.retained_cents + int(str(row["retained_cents"])),
                )
                break
    return bands


@dataclass(frozen=True, slots=True)
class FunderProvision:
    """What one funder's late money is expected to lose, at the same rates."""

    funder_reference: str
    due_cents: int
    provision_cents: int


def provision_by_funder(
    database: Database,
    *,
    as_of: date,
    rates_bp: tuple[int, ...] = DEFAULT_PROVISION_RATES_BP,
    funder_reference: str | None = None,
) -> list[FunderProvision]:
    """The same rates applied to each funder's own bands, biggest loss first.

    A provision is a figure somebody has to explain, and the explanation is usually
    one funder with a lot of old debt rather than the agency as a whole. The bands
    and the rates are the band report's own, so these lines add up to the total it
    shows: a per-funder breakdown that did not add up would be a second provision.
    """
    rates = checked_rates(rates_bp)
    wanted = None
    if funder_reference:
        # A funder nobody has must not read as "this funder holds nothing": the desk would take
        # an empty table as an answer. Resolve it, and let the refusal say what is wrong.
        wanted = require_funder(database, funder_reference).reference
    totals: dict[str, list[int]] = {}
    for invoice in billing_store.ageing(database, as_of=as_of):
        if wanted is not None and invoice.funder_reference != wanted:
            continue
        days_late = (as_of - invoice.due_on).days
        for index, (_, low, high) in enumerate(money_reports.AGEING_BUCKETS):
            if low <= days_late <= high:
                entry = totals.setdefault(invoice.funder_reference, [0, 0])
                entry[0] += invoice.due_cents
                entry[1] += apply_rate_bp(invoice.due_cents, rates[index])
                break
    return [
        FunderProvision(
            funder_reference=reference,
            due_cents=amounts[0],
            provision_cents=amounts[1],
        )
        for reference, amounts in sorted(totals.items(), key=lambda item: (-item[1][1], item[0]))
    ]
