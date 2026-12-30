"""What the month's supervisions actually were.

A supervision is read against the month it was held in; the share is of that month's total.
"""

from __future__ import annotations

from datetime import date, datetime, timezone

import pytest

from rotessa.clock import FrozenClock
from rotessa.domain import supervision_kind_mix
from rotessa.errors import InputError
from rotessa.specs.enums import SupervisionKind
from rotessa.store import supervisions as supervision_store
from rotessa.store.database import Database
from rotessa.store.records import Supervision
from tests.cli_harness import json_ok, run, seed
from tests.factories import CARER_ID, Window

CLOCK = FrozenClock(datetime(2026, 3, 16, 12, 0, tzinfo=timezone.utc))

WINDOW: Window = {"start": date(2026, 1, 1), "end": date(2026, 2, 28)}


def a_supervision(database: Database, *, suffix: str, kind: SupervisionKind, held_on: date) -> None:
    """One supervision for the seeded carer."""
    supervision_store.insert(
        database,
        Supervision(
            id=f"sup_{suffix}",
            carer_id=CARER_ID,
            kind=kind,
            held_on=held_on,
            supervisor="manager",
            notes="",
            next_due_on=held_on.replace(month=held_on.month + 1),
            created_at=CLOCK.now(),
            created_by="manager",
        ),
    )


def test_one_to_ones_are_read_apart_from_the_rest(database: Database, seeded: None) -> None:
    a_supervision(database, suffix="a", kind=SupervisionKind.ONE_TO_ONE, held_on=date(2026, 1, 8))
    a_supervision(database, suffix="b", kind=SupervisionKind.APPRAISAL, held_on=date(2026, 1, 9))
    a_supervision(database, suffix="c", kind=SupervisionKind.ONE_TO_ONE, held_on=date(2026, 1, 20))

    report = supervision_kind_mix.supervision_kind_mix(database, **WINDOW)

    january = report.months[0]
    assert january.supervisions == 3
    assert january.one_to_one == 2
    assert january.one_to_one_share == pytest.approx(2 / 3)
    assert report.one_to_one == 2


def test_a_month_with_no_supervision_has_no_share(database: Database, seeded: None) -> None:
    a_supervision(database, suffix="d", kind=SupervisionKind.SPOT_CHECK, held_on=date(2026, 1, 5))

    report = supervision_kind_mix.supervision_kind_mix(database, **WINDOW)

    assert report.months[1].one_to_one_share is None
    assert report.months[0].one_to_one == 0


def test_a_backwards_window_is_refused(database: Database, seeded: None) -> None:
    with pytest.raises(InputError):
        supervision_kind_mix.supervision_kind_mix(
            database, start=date(2026, 3, 1), end=date(2026, 2, 1)
        )


def test_the_report_reads_from_the_command_line(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    rows = json_ok(
        capsys, "report", "supervision-kind-mix", "--from", "2026-01-01", "--to", "2026-02-28"
    )

    assert [row["month"] for row in rows] == ["2026-01", "2026-02"]


def test_the_report_can_be_handed_over_as_a_file(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)

    status, out, _ = run(
        capsys,
        "report",
        "supervision-kind-mix",
        "--from",
        "2026-01-01",
        "--to",
        "2026-02-28",
        "--csv",
    )

    assert status == 0
    assert out.splitlines()[0] == ("month,supervisions,one_to_one,other,carers,one_to_one_share")
