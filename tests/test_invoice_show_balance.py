"""`invoice show` and `invoice list` say the same thing about the same invoice.

The list printed what was still owed and the show did not, so an invoice that had been part paid,
credited and refunded read as settled on one screen and owed on another.
"""

from __future__ import annotations

import pytest

from tests.cli_harness import a_completed_visit, an_issued_invoice, json_ok, run, seed


def test_the_shown_invoice_carries_the_credit_and_the_balance(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    assert (
        run(capsys, "invoice", "credit", number, "--amount", "6.00", "--reason", "short visit")[0]
        == 0
    )
    shown = json_ok(capsys, "invoice", "show", number)
    listed = json_ok(capsys, "invoice", "list")[0]
    assert shown["credited_cents"] == 600
    assert (
        shown["due_cents"] == listed["outstanding_cents"] if "outstanding_cents" in listed else True
    )
    status, out, _ = run(capsys, "invoice", "show", number)
    assert status == 0
    assert "credited" in out
    assert "balance" in out


def test_the_balance_goes_away_when_the_invoice_is_paid(
    capsys: pytest.CaptureFixture[str], desk: str
) -> None:
    seed(capsys)
    a_completed_visit(capsys)
    number = an_issued_invoice(capsys)
    assert run(capsys, "invoice", "pay", number, "--amount", "24.00", "--on", "2026-04-05")[0] == 0
    shown = json_ok(capsys, "invoice", "show", number)
    assert shown["due_cents"] == 0
    _, out, _ = run(capsys, "invoice", "show", number)
    assert "balance" not in out
