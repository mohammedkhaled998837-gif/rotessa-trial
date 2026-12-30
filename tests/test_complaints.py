"""Complaints: recorded on the day they arrive, and handled on a clock.

The timescales are three days to acknowledge and twenty-eight to answer. The
tool records the truth rather than refusing a late answer, so the tests check
that the lateness is measured, not that it is prevented.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import complaint_reports, complaints
from rotessa.errors import DuplicateError, InputError, RuleError
from rotessa.specs.enums import ComplaintState
from rotessa.store.database import Database
from tests.factories import seed_desk

CLOCK = FrozenClock(datetime(2026, 3, 16, 9, 0, tzinfo=timezone.utc))
MONDAY = date(2026, 3, 2)


@pytest.fixture
def desk(database: Database) -> Database:
    seed_desk(database, CLOCK.now())
    return database


def record(desk: Database, **kwargs: object):
    fields: dict[str, object] = {
        "reference": "CMP-001",
        "raised_by": "Ruth Mensah, daughter",
        "summary": "the carer arrived forty minutes late and did not ring",
        "received_on": MONDAY,
        "actor": "coordinator",
    }
    fields.update(kwargs)
    return complaints.record(desk, CLOCK, **fields)  # type: ignore[arg-type]


def test_a_complaint_is_recorded_open(desk: Database) -> None:
    complaint = record(desk)

    assert complaint.state is ComplaintState.OPEN
    assert complaint.reference == "CMP-001"
    assert complaint.acknowledged_on is None


def test_the_same_reference_twice_is_refused(desk: Database) -> None:
    record(desk)

    with pytest.raises(DuplicateError) as caught:
        record(desk)

    assert "already on the record" in str(caught.value)


def test_a_complaint_needs_a_summary(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, summary="  ")

    assert "needs a summary" in str(caught.value)


def test_a_complaint_cannot_arrive_in_the_future(desk: Database) -> None:
    with pytest.raises(InputError) as caught:
        record(desk, received_on=CLOCK.now().date() + timedelta(days=1))

    assert "cannot arrive in the future" in str(caught.value)


def test_a_complaint_is_acknowledged_then_answered_then_closed(desk: Database) -> None:
    complaint = record(desk)

    acknowledged = complaints.acknowledge(
        desk, CLOCK, complaint_id=complaint.id, on=MONDAY + timedelta(days=1), actor="manager"
    )
    assert acknowledged.state is ComplaintState.ACKNOWLEDGED

    answered = complaints.respond(
        desk,
        CLOCK,
        complaint_id=complaint.id,
        outcome="the carer was delayed by traffic; the office now rings ahead",
        on=MONDAY + timedelta(days=20),
        actor="manager",
    )
    assert answered.state is ComplaintState.ANSWERED

    closed = complaints.close(
        desk, CLOCK, complaint_id=complaint.id, on=MONDAY + timedelta(days=21), actor="manager"
    )
    assert closed.state is ComplaintState.CLOSED


def test_a_complaint_cannot_be_closed_without_an_answer(desk: Database) -> None:
    complaint = record(desk)

    with pytest.raises(RuleError) as caught:
        complaints.close(desk, CLOCK, complaint_id=complaint.id, actor="manager")

    assert "no answer yet" in str(caught.value)


def test_an_acknowledgement_cannot_predate_the_complaint(desk: Database) -> None:
    complaint = record(desk)

    with pytest.raises(InputError) as caught:
        complaints.acknowledge(
            desk, CLOCK, complaint_id=complaint.id, on=MONDAY - timedelta(days=1), actor="manager"
        )

    assert "cannot predate" in str(caught.value)


def test_a_late_acknowledgement_is_reported_not_refused(desk: Database) -> None:
    complaint = record(desk)

    rows = complaint_reports.open_complaints(desk, as_of=MONDAY + timedelta(days=10))

    assert rows[0].complaint.id == complaint.id
    assert rows[0].days_held == 10
    assert rows[0].acknowledge_overdue is True
    assert rows[0].respond_overdue is False


def test_an_unanswered_complaint_past_the_response_time_is_overdue(desk: Database) -> None:
    complaint = record(desk)
    complaints.acknowledge(
        desk, CLOCK, complaint_id=complaint.id, on=MONDAY + timedelta(days=1), actor="manager"
    )

    rows = complaint_reports.open_complaints(desk, as_of=MONDAY + timedelta(days=29))

    assert rows[0].acknowledge_overdue is False
    assert rows[0].respond_overdue is True
    assert complaint_reports.respond_by(complaint) == MONDAY + timedelta(days=28)


def test_a_closed_complaint_leaves_the_open_page(desk: Database) -> None:
    complaint = record(desk)
    complaints.acknowledge(
        desk, CLOCK, complaint_id=complaint.id, on=MONDAY + timedelta(days=1), actor="manager"
    )
    complaints.respond(
        desk,
        CLOCK,
        complaint_id=complaint.id,
        outcome="answered in full",
        on=MONDAY + timedelta(days=5),
        actor="manager",
    )
    complaints.close(
        desk, CLOCK, complaint_id=complaint.id, on=MONDAY + timedelta(days=6), actor="manager"
    )

    assert complaint_reports.open_complaints(desk, as_of=MONDAY + timedelta(days=60)) == []


def test_the_open_complaint_page_reports_what_is_late(desk: Database) -> None:
    record(desk)

    rows = complaint_reports.open_complaints(desk, as_of=MONDAY + timedelta(days=30))

    assert rows[0].acknowledge_overdue is True
    assert rows[0].respond_overdue is True


def test_the_compliance_page_counts_open_complaints(desk: Database) -> None:
    from rotessa.domain import compliance

    record(desk)

    summary = compliance.summarise(desk, start=MONDAY, end=MONDAY)

    assert summary.complaints_open == 1


def test_a_close_cannot_predate_the_complaint(desk: Database) -> None:
    """Answering refuses a day before the complaint, so closing must refuse it too."""
    complaint = record(desk)
    complaints.respond(
        desk,
        CLOCK,
        complaint_id=complaint.id,
        outcome="the carer was delayed by traffic; the office now rings ahead",
        on=MONDAY + timedelta(days=2),
        actor="manager",
    )

    with pytest.raises(InputError) as caught:
        complaints.close(
            desk, CLOCK, complaint_id=complaint.id, on=MONDAY - timedelta(days=1), actor="manager"
        )

    assert "before it was received" in str(caught.value)


def test_a_close_cannot_predate_the_answer(desk: Database) -> None:
    complaint = record(desk)
    complaints.respond(
        desk,
        CLOCK,
        complaint_id=complaint.id,
        outcome="the carer was delayed by traffic; the office now rings ahead",
        on=MONDAY + timedelta(days=5),
        actor="manager",
    )

    with pytest.raises(InputError) as caught:
        complaints.close(
            desk, CLOCK, complaint_id=complaint.id, on=MONDAY + timedelta(days=3), actor="manager"
        )

    assert "before the answer went out" in str(caught.value)
