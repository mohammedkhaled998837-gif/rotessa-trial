"""The CSV statement: the shape a spreadsheet needs, and the figures it must keep.

The file is read by a machine on the other side, so the tests care about the two
things a hand-written export gets wrong: a column that only some rows fill, and a
money value that went through a float on the way out.
"""

from __future__ import annotations

import csv
import io

import pytest

from rotessa.cli.render.billing import statement_csv
from tests.cli_harness import a_completed_visit, an_issued_invoice, run, seed


def rows_of(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text)))


def test_every_row_has_the_same_columns(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-20")

    status, out, _ = run(
        capsys,
        "funder",
        "statement",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )

    assert status == 0
    rows = rows_of(out)
    assert rows[0] == ["date", "kind", "reference", "detail", "amount", "balance"]
    assert {len(row) for row in rows} == {6}


def test_the_opening_balance_comes_first_and_the_closing_last(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-03-20")

    _, out, _ = run(
        capsys,
        "funder",
        "statement",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )
    rows = rows_of(out)

    assert rows[1][1] == "opening"
    assert rows[-1][1] == "closing"
    assert rows[-1][5] == "0.00"


def test_money_is_written_from_cents(capsys: pytest.CaptureFixture[str], desk: str) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    an_issued_invoice(capsys)

    _, out, _ = run(
        capsys,
        "funder",
        "statement",
        "FUN-001",
        "--from",
        "2026-03-01",
        "--to",
        "2026-03-31",
        "--csv",
    )
    amounts = [row[4] for row in rows_of(out) if row[1] == "invoice"]

    assert amounts == ["24.00"]


def test_a_negative_amount_keeps_its_sign() -> None:
    from datetime import date

    from rotessa.domain.statement import Statement, StatementLine

    account = Statement(
        funder_reference="FUN-001",
        funder_name="Example",
        period_start=date(2026, 3, 1),
        period_end=date(2026, 3, 31),
        opening_cents=1000,
        lines=(
            StatementLine(
                on=date(2026, 3, 5),
                kind="credit",
                reference="CRN-1",
                detail="short visit",
                amount_cents=-250,
                balance_cents=750,
            ),
        ),
    )

    assert ",-2.50,7.50" in statement_csv(account)
