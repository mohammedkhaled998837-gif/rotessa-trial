"""A day of work on an empty database, the way a new desk would run it.

The README is the first thing a desk reads, so the commands in it are run here exactly as they are
written, in order, against a database that did not exist a moment ago. Every figure the program
prints afterwards is compared with a figure worked out by hand in this file, and the mistakes the
desk will make are tried too: the same invoice twice, a period that overlaps, a payment larger than
the debt, a visit that ran far past its booking.

    python scripts/workday.py            # the day, with the table it prints
    python scripts/workday.py --quiet    # only failures and the exit status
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


def run(args: list[str], *, expect: int = 0) -> tuple[int, str, str]:
    """One command, exactly as the desk would type it."""
    result = subprocess.run(
        [sys.executable, "-m", "rotessa", *args],
        capture_output=True,
        text=True,
        check=False,
        env=os.environ.copy(),
    )
    if result.returncode != expect:
        FAILURES.append(f"{' '.join(args)}: exit {result.returncode}, wanted {expect}")
    return result.returncode, result.stdout, result.stderr


def as_json(args: list[str]) -> object:
    _, out, _ = run([*args, "--json"])
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        FAILURES.append(f"{' '.join(args)}: not JSON")
        return {}


def as_record(args: list[str]) -> dict[str, object]:
    result = as_json(args)
    if isinstance(result, dict):
        return result
    FAILURES.append(f"{' '.join(args)}: expected a record")
    return {}


def money(cents: int) -> str:
    return f"{cents / 100:.2f}"


def check(operation: str, expected: str, actual: str) -> None:
    ROWS.append((operation, expected, actual))
    if expected != actual:
        FAILURES.append(f"{operation}: worked out {expected}, program says {actual}")


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="rotessa-workday-"))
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
                "120",
            ]
        )
        run(["client", "add", "--name", "Ada Mensah", "--funder", "FUN-001", "--city", "Leeds"])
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
                "--skill",
                "moving",
            ]
        )
        run(["plan", "review", "CLI-0001", "--on", "2026-06-01", "--next-due", "2026-09-01"])
        run(
            [
                "carer",
                "add",
                "--name",
                "Nadia Haddad",
                "--contract",
                "600",
                "--pay",
                "15.00",
                "--skill",
                "moving",
            ]
        )
        run(
            [
                "training",
                "add",
                "CAR-0001",
                "--course",
                "moving_and_handling",
                "--completed",
                "2026-02-02",
            ]
        )
        run(["rota", "generate", "CLI-0001", "--from", "2026-03-02", "--to", "2026-03-15"])
        run(["rota", "cover", "--from", "2026-03-02", "--to", "2026-03-15"])
        day = as_json(["visit", "day", "--on", "2026-03-02"])
        visit_id = day[0]["id"] if isinstance(day, list) and day else ""
        run(["visit", "start", visit_id, "--at", "09:05"])
        run(["visit", "complete", visit_id, "--minutes", "55"])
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
        invoices = as_json(["invoice", "list"])
        number = invoices[0]["number"] if isinstance(invoices, list) and invoices else ""
        run(["invoice", "issue", number, "--on", "2026-04-01"])
        run(
            [
                "invoice",
                "credit",
                number,
                "--amount",
                "6.00",
                "--reason",
                "short visit",
                "--on",
                "2026-04-02",
            ]
        )
        shown = as_record(["invoice", "show", number])
        statement = as_record(
            ["funder", "statement", "FUN-001", "--from", "2026-03-01", "--to", "2026-03-31"]
        )

        # 55 minutes at 24.00 an hour, one visit, no tax, then a 6.00 credit.
        check("invoice total", "2200", str(shown.get("total_cents")))
        check("credit taken off", "1600", str(shown.get("due_cents")))
        # No claim existed at the March close. The April 1 issue adds 22.00 and
        # the April 2 credit takes off 6.00, leaving 16.00 at the April close.
        april = as_record(
            ["funder", "statement", "FUN-001", "--from", "2026-04-01", "--to", "2026-04-30"]
        )
        check("march closing", "0", str(statement.get("closing_cents")))
        check("april closing", "1600", str(april.get("closing_cents")))

        # The hours report has to agree with the invoice it just built: 55 minutes delivered in
        # March and 55 minutes billed for March, even though the issue was on April 1.
        hours = as_json(["report", "billing-hours", "--from", "2026-03-01", "--to", "2026-03-31"])
        march = (
            [row for row in hours if row["month"] == "2026-03"] if isinstance(hours, list) else []
        )
        check("march delivered", "55", str(march[0]["delivered_minutes"]) if march else "none")
        check("march billed", "55", str(march[0]["billed_minutes"]) if march else "none")

        # The mistakes: each one has to be refused, not accepted.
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
            ],
            expect=2,
        )
        run(
            [
                "invoice",
                "build",
                "--funder",
                "FUN-001",
                "--from",
                "2026-03-15",
                "--to",
                "2026-04-15",
            ],
            expect=2,
        )
        run(["payment", "add", number, "--amount", "999.00", "--method", "bank_transfer"], expect=2)
        run(["visit", "complete", visit_id, "--minutes", "200"], expect=2)

        if not QUIET:
            print(f"{'operation':28} {'worked out':>12} {'program':>12}")
            for operation, expected, actual in ROWS:
                print(f"{operation:28} {expected:>12} {actual:>12}")
        for failure in FAILURES:
            print(f"FAIL {failure}")
        print("workday: ok" if not FAILURES else f"workday: {len(FAILURES)} failures")
        return 1 if FAILURES else 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
