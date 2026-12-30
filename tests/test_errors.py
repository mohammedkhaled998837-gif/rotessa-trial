"""The error taxonomy is a contract: codes are unique, stable, and documented."""

from __future__ import annotations

import pytest

from rotessa.errors import (
    ERROR_TYPES,
    ConflictError,
    ExitStatus,
    InputError,
    NegativeAnswerError,
    RotessaError,
    error_for_code,
    known_codes,
)


def test_every_error_type_has_a_unique_code() -> None:
    codes = [cls.code for cls in ERROR_TYPES]
    assert len(codes) == len(set(codes))


def test_codes_are_lowercase_dotted_namespaces() -> None:
    for code in known_codes():
        assert code == code.lower()
        assert "." in code


def test_exit_status_contract() -> None:
    assert int(ExitStatus.OK) == 0
    assert int(ExitStatus.NEGATIVE) == 1
    assert int(ExitStatus.UNUSABLE) == 2


def test_unusable_failures_exit_two() -> None:
    assert int(InputError("bad").exit_status) == 2
    assert int(ConflictError("nope").exit_status) == 2


def test_negative_answer_exits_one() -> None:
    error = NegativeAnswerError("unit is already on hire")
    assert int(error.exit_status) == 1
    assert error.code == "answer.negative"


def test_report_carries_code_message_and_status() -> None:
    error = InputError("amount must be a whole number of cents", context={"field": "amount"})
    report = error.to_report()
    assert report.code == "input.invalid"
    assert report.message == "amount must be a whole number of cents"
    assert report.exit_status == 2
    assert report.to_dict() == {
        "error": {
            "code": "input.invalid",
            "message": "amount must be a whole number of cents",
            "exit_status": 2,
            "context": {"field": "amount"},
        }
    }


def test_hint_is_optional_in_the_payload() -> None:
    report = InputError("bad", hint="pass a positive integer").to_report()
    assert report.to_dict()["error"]["hint"] == "pass a positive integer"
    assert "hint" not in InputError("bad").to_report().to_dict()["error"]


def test_str_includes_the_code() -> None:
    assert str(RotessaError("boom")) == "internal.unexpected: boom"


def test_lookup_by_code_round_trips() -> None:
    assert error_for_code("state.conflict") is ConflictError


def test_lookup_of_unknown_code_raises() -> None:
    with pytest.raises(KeyError):
        error_for_code("not.a.code")


def test_context_is_read_only() -> None:
    error = InputError("bad", context={"field": "amount"})
    with pytest.raises(TypeError):
        error.context["field"] = "other"  # type: ignore[index]
