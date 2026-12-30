"""The provision report: the arithmetic per band, and the two ways it can mislead.

A provision is an estimate, so the tests pin what makes it honest: the bands are the
ageing report's own, the rate multiplies once, and a rate list that does not cover
every band is refused rather than silently padded.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import billing, provision
from rotessa.errors import InputError
from rotessa.money import apply_rate_bp
from rotessa.store.database import Database
from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed
from tests.factories import a_visit

CLOCK = FrozenClock(datetime(2026, 4, 20, 18, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def issued(database: Database, seeded: None) -> str:
    """An issued invoice for an hour of care: 24.00."""
    a_visit(database, CLOCK.now(), day_on=MONDAY, minutes=60)
    invoice = billing.build_invoice(
        database,
        CLOCK,
        funder_reference="FUN-001",
        period_start=MONDAY,
        period_end=MONDAY + timedelta(days=6),
        actor="billing",
    )
    billing.issue_invoice(
        database, CLOCK, number=invoice.number, actor="billing", issued_on=date(2026, 3, 9)
    )
    return invoice.number


def test_every_band_is_reported_even_when_it_is_empty(database: Database, issued: str) -> None:
    rows = provision.provision(database, as_of=date(2026, 4, 30))

    assert [row.label for row in rows] == ["1-30 days", "31-60 days", "61-90 days", "over 90 days"]


def test_the_provision_is_the_rate_applied_once(database: Database, issued: str) -> None:
    rows = provision.provision(database, as_of=date(2026, 4, 30), rates_bp=(0, 500, 2_000, 5_000))
    owed = [row for row in rows if row.due_cents]

    assert owed, "the fixture should leave something overdue"
    for row in owed:
        assert row.provision_cents == apply_rate_bp(row.due_cents, row.rate_bp)


def test_a_rate_for_every_band_is_required(database: Database, issued: str) -> None:
    with pytest.raises(InputError) as caught:
        provision.provision(database, as_of=date(2026, 4, 30), rates_bp=(0, 500))

    assert "rate is needed" in str(caught.value)


def test_a_rate_outside_a_percentage_is_refused(database: Database, issued: str) -> None:
    with pytest.raises(InputError):
        provision.provision(database, as_of=date(2026, 4, 30), rates_bp=(0, 500, 2_000, 10_001))


def test_nothing_late_provides_nothing(database: Database, issued: str) -> None:
    rows = provision.provision(database, as_of=date(2026, 3, 10))

    assert all(row.provision_cents == 0 for row in rows)


def test_the_command_reports_the_bands_and_the_total(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    report = json_ok(capsys, "report", "provision", "--as-of", "2026-04-30", "--rate-1-30", "10")

    assert next(row["label"] for row in report["buckets"]) == "1-30 days"
    assert report["buckets"][0]["rate_bp"] == 1000
    assert report["total_cents"] == sum(row["provision_cents"] for row in report["buckets"])


def test_the_reports_can_be_narrowed_to_one_funder(database: Database, issued: str) -> None:
    ours = provision.provision(
        database,
        as_of=date(2026, 4, 30),
        rates_bp=(1_000, 1_000, 1_000, 1_000),
        funder_reference="FUN-001",
    )
    theirs = provision.provision(
        database,
        as_of=date(2026, 4, 30),
        rates_bp=(1_000, 1_000, 1_000, 1_000),
        funder_reference="FUN-999",
    )

    assert sum(row.due_cents for row in ours) > 0
    assert sum(row.due_cents for row in theirs) == 0


def test_the_ageing_report_takes_the_same_filter(database: Database, issued: str) -> None:
    from rotessa.domain import money_reports

    ours = money_reports.ageing(database, as_of=date(2026, 4, 30), funder_reference="fun-001")
    theirs = money_reports.ageing(database, as_of=date(2026, 4, 30), funder_reference="FUN-999")

    assert sum(bucket.due_cents for bucket in ours) > 0
    assert sum(bucket.due_cents for bucket in theirs) == 0


# The provision per funder: the same rates, applied to each funder's own bands.


def test_each_funder_carries_its_own_share_of_the_provision(
    database: Database, issued: str
) -> None:
    rows = provision.provision_by_funder(database, as_of=date(2026, 6, 30))

    assert [row.funder_reference for row in rows] == ["FUN-001"]
    assert rows[0].due_cents == 2400
    assert rows[0].provision_cents == apply_rate_bp(2400, 2_000)


def test_the_funder_lines_add_up_to_the_band_total(database: Database, issued: str) -> None:
    bands = provision.provision(database, as_of=date(2026, 6, 30))
    funders = provision.provision_by_funder(database, as_of=date(2026, 6, 30))

    assert sum(row.provision_cents for row in funders) == sum(
        bucket.provision_cents for bucket in bands
    )


def test_a_funder_with_nothing_late_is_not_a_line(database: Database, seeded: None) -> None:
    rows = provision.provision_by_funder(database, as_of=date(2026, 4, 20))

    assert rows == []


def test_a_funder_nobody_has_is_refused(database: Database, issued: str) -> None:
    """An empty table would read as "this funder holds nothing", which is an answer, not a gap."""
    with pytest.raises(InputError):
        provision.provision_by_funder(database, as_of=date(2026, 6, 30), funder_reference="FUN-999")


def test_a_funder_with_nothing_held_has_an_empty_breakdown(database: Database, issued: str) -> None:
    rows = provision.provision_by_funder(
        database, as_of=date(2026, 1, 31), funder_reference="FUN-001"
    )

    assert rows == []


def test_the_command_breaks_the_provision_down(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    rows = json_ok(capsys, "report", "provision", "--as-of", "2026-06-30", "--by-funder")

    assert len(rows) == 1
    assert rows[0]["funder"] == "FUN-001"
    assert rows[0]["provision_cents"] > 0


def test_the_breakdown_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    status, out, _ = run(
        capsys, "report", "provision", "--as-of", "2026-06-30", "--by-funder", "--csv"
    )

    rows = [line.split(",") for line in out.strip().splitlines()]
    assert status == 0
    assert rows[0] == ["funder", "due", "provision"]
    assert rows[1][0] == "FUN-001"
    assert all(len(row) == 3 for row in rows)
