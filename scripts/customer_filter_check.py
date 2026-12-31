"""A filter that is given the wrong thing says so, and a filter given the right thing works.

A report that quietly returns every client when it is handed a client it does not know is worse
than one that fails: the desk reads a whole agency's numbers as one client's. This runs the
filtered reports three ways - the reference, the row id, and a reference nobody has - and insists
the first two agree and the third is refused.

    python scripts/customer_filter_check.py            # the table
    python scripts/customer_filter_check.py --quiet    # only failures
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

QUIET = "--quiet" in sys.argv
FAILURES: list[str] = []
ROWS: list[tuple[str, str, str]] = []

#: The commands that take a client or a funder filter, and what else they need to run.
FILTERED: tuple[tuple[str, list[str]], ...] = (
    ("incident", "list", "--client"),
    ("client", "list", "--funder"),
    ("invoice", "list", "--funder"),
    ("report", "retention-ageing", "--funder"),
)

#: The arguments each of those needs besides its filter.
_EXTRA = {
    ("incident", "list"): ["--from", "2026-03-01", "--to", "2026-03-31"],
    ("report", "retention-ageing"): ["--as-of", "2026-03-31"],
}


def run(args: list[str]) -> tuple[int, str, str]:
    result = subprocess.run(
        [sys.executable, "-m", "rotessa", *args],
        capture_output=True,
        text=True,
        check=False,
        env=os.environ.copy(),
    )
    return result.returncode, result.stdout, result.stderr


def as_json(args: list[str]) -> tuple[int, object]:
    status, out, _ = run([*args, "--json"])
    try:
        return status, json.loads(out)
    except json.JSONDecodeError:
        return status, None


def _cases() -> list[tuple[list[str], str]]:
    """Every filtered command, with the reference it should find."""
    cases = []
    for *command, flag in FILTERED:
        reference = "CLI-0001" if flag == "--client" else "FUN-001"
        args = [*command, flag, reference, *_EXTRA.get(tuple(command), [])]
        cases.append((args, flag))
    return cases


def _with(command: list[str], flag: str, value: str) -> list[str]:
    """The same command with its filter pointed somewhere else."""
    out = list(command)
    out[out.index(flag) + 1] = value
    return out


def _ids() -> dict[str, str]:
    """The real row ids behind the seeded client and funder, read from the program."""
    _, clients = as_json(["client", "list"])
    _, funders = as_json(["funder", "list"])
    return {
        "--client": clients[0]["id"] if isinstance(clients, list) and clients else "",
        "--funder": funders[0]["id"] if isinstance(funders, list) and funders else "",
    }


def check(name: str, expected: str, actual: str) -> None:
    ROWS.append((name, expected, actual))
    if expected != actual:
        FAILURES.append(f"{name}: expected {expected}, got {actual}")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="rotessa-filter-"))
    os.environ["ROTESSA_DB"] = str(work / "desk.db")
    os.environ["ROTESSA_ACTOR"] = "coordinator"
    try:
        run(["db", "init"])
        run(
            [
                "funder",
                "add",
                "--name",
                "City Council",
                "--rate",
                "24.00",
                "--funded-minutes",
                "600",
            ]
        )
        run(["client", "add", "--name", "Ada Mensah", "--funder", "FUN-001", "--city", "Leeds"])
        run(["client", "add", "--name", "Ben Osei", "--funder", "FUN-001", "--city", "Leeds"])
        run(["plan", "add", "CLI-0001", "--starts", "2026-03-02", "--review-due", "2026-06-01"])
        run(
            [
                "plan",
                "line",
                "CLI-0001",
                "--weekday",
                "mon",
                "--from",
                "09:00",
                "--to",
                "11:00",
                "--minutes",
                "60",
                "--task",
                "personal care",
            ]
        )
        run(["carer", "add", "--name", "Nadia Haddad", "--contract", "600", "--pay", "15.00"])
        run(["rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-09"])
        run(["rota", "cover", "--from", "2026-03-02", "--to", "2026-03-09"])
        _, day = as_json(["visit", "day", "--on", "2026-03-02"])
        for visit in day if isinstance(day, list) else []:
            run(["visit", "start", visit["id"], "--at", "09:05"])
            run(["visit", "complete", visit["id"], "--minutes", "60"])
        run(
            [
                "invoice",
                "build",
                "--funder",
                "FUN-001",
                "--from",
                "2026-03-01",
                "--to",
                "2026-03-31",
            ]
        )
        _, invoices = as_json(["invoice", "list"])
        number = invoices[0]["number"] if isinstance(invoices, list) and invoices else ""
        run(["invoice", "issue", number])

        ids = _ids()
        for command, flag in _cases():
            name = " ".join(command[:2])
            status, by_reference = as_json(command)
            check(f"{name} by reference", "0", str(status))
            by_id = as_json(_with(command, flag, ids[flag]))
            check(
                f"{name} by id",
                json.dumps(by_reference, sort_keys=True),
                json.dumps(by_id[1], sort_keys=True),
            )
            wrong = run(_with(command, flag, "ZZZ-9999"))
            check(f"{name} unknown", "refused", "refused" if wrong[0] != 0 else "accepted")

        if not QUIET:
            print(f"{'check':38} {'wanted':>8} {'program':>8}")
            for name, expected, actual in ROWS:
                print(f"{name:38} {expected:>8} {actual:>8}")
        for failure in FAILURES:
            print(f"FAIL {failure}")
        print("filters: ok" if not FAILURES else f"filters: {len(FAILURES)} failures")
        return 1 if FAILURES else 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
