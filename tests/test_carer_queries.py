"""A larger team changes the answers, never the number of reads."""

from datetime import timedelta

from rotessa.domain.absence_by_carer import absence_by_carer
from rotessa.domain.absence_overlap import absence_overlap
from rotessa.domain.absence_share import absence_share
from rotessa.domain.coverage import candidates
from rotessa.specs.enums import AbsenceKind
from rotessa.store import absences
from rotessa.store.database import Database
from rotessa.store.records import Absence
from tests.test_coverage import CLOCK, MONDAY, a_carer, a_visit, seed


def test_reads_for_five_and_fifty_carers(database: Database) -> None:
    seed(database)
    visit = a_visit(database)
    counts = []
    for size in (5, 50):
        for index in range(0 if size == 5 else 5, size):
            reference = f"CAR-{index:03d}"
            skills = ("moving_and_handling",) if index else ()
            carer = a_carer(database, reference=reference, skills=skills)
            for offset in (0, 1):
                absences.insert(
                    database,
                    Absence(
                        id=f"spell-{index}-{offset}",
                        carer_id=carer.id,
                        kind=AbsenceKind.SICKNESS,
                        starts_on=MONDAY - timedelta(days=offset),
                        ends_on=MONDAY if offset else None,
                        reason="illness",
                        return_to_work_on=None,
                        interviewed_by="",
                        interview_notes="",
                        created_at=CLOCK.now(),
                        created_by="office",
                    ),
                )
        statements: list[str] = []
        database.connection.set_trace_callback(statements.append)
        try:
            available, refused = candidates(database, visit)
            cover_reads = len(statements)
            statements.clear()
            rows = absence_by_carer(database, start=MONDAY, end=MONDAY)
            spell_reads = len(statements)
            statements.clear()
            share = absence_share(database, start=MONDAY, end=MONDAY)
            share_reads = len(statements)
            statements.clear()
            overlap = absence_overlap(database)
            counts.append((cover_reads, spell_reads, share_reads, len(statements)))
        finally:
            database.connection.set_trace_callback(None)

        assert [item.carer.reference for item in available] == [
            f"CAR-{index:03d}" for index in range(1, size)
        ]
        assert [(item.carer_reference, item.cause) for item in refused] == [("CAR-000", "skill")]
        assert len(rows) == size
        assert all(row.spells == row.days == 2 for row in rows)
        assert share.days == 2 * size
        assert overlap.pairs == overlap.carers == size
    assert counts[0] == counts[1]
    assert counts[0][1:] == (1, 1, 1)
