"""Every report, run against more rows than any page holds.

A report that reads a page of rows and totals them reports on the page. The only way to see that
is to give the database more rows than the page and ask the report a question whose answer is known
from SQL. This seeds a thousand of everything - more than the 500 and 1,000 that the pages used to
be - runs the reports, and compares what they say with what the database says.

    python scripts/scale_check.py           # the comparison table
    python scripts/scale_check.py --quiet   # only failures and the exit status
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
CLIENTS = 1_001
CARERS = 1_001
INVOICES = 10_001
FAILURES: list[str] = []


def run(args: list[str]) -> tuple[int, str]:
    result = subprocess.run(
        [sys.executable, "-m", "rotessa", *args],
        capture_output=True,
        text=True,
        check=False,
        env=os.environ.copy(),
    )
    return result.returncode, result.stdout


def as_json(args: list[str]) -> object:
    status, out = run([*args, "--json"])
    if status != 0:
        FAILURES.append(f"{' '.join(args)}: exit {status}")
        return []
    try:
        return json.loads(out)
    except json.JSONDecodeError:
        FAILURES.append(f"{' '.join(args)}: not JSON")
        return []


def main() -> int:
    work = Path(tempfile.mkdtemp(prefix="rotessa-scale-"))
    os.environ["ROTESSA_DB"] = str(work / "scale.db")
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
        sys.path.insert(0, str(Path("src").resolve()))
        from rotessa.store.database import Database

        database = Database.open(Path(os.environ["ROTESSA_DB"]))
        try:
            _seed(database)
            counts = _counts(database)
        finally:
            database.close()

        # Each report is asked a question whose answer SQL already gave.
        rows = [
            ("clients", counts["clients"], len(as_json(["client", "list", "--limit", "20000"]))),
            ("carers", counts["carers"], len(as_json(["carer", "list", "--limit", "20000"]))),
            ("invoices", counts["invoices"], len(as_json(["invoice", "list", "--limit", "20000"]))),
            (
                "invoiced money",
                str(counts["invoiced_cents"]),
                str(
                    sum(
                        row["total_cents"]
                        for row in as_json(["invoice", "list", "--limit", "20000"])
                    )
                ),
            ),
        ]
        if not QUIET:
            print(f"{'question':18} {'SQL':>12} {'program':>12}")
            for name, expected, actual in rows:
                print(f"{name:18} {expected:>12} {actual:>12}")
        for name, expected, actual in rows:
            if str(expected) != str(actual):
                FAILURES.append(f"{name}: SQL says {expected}, the program says {actual}")
        for failure in FAILURES:
            print(f"FAIL {failure}")
        print("scale: ok" if not FAILURES else f"scale: {len(FAILURES)} failures")
        return 1 if FAILURES else 0
    finally:
        shutil.rmtree(work, ignore_errors=True)


def _seed(database) -> None:
    """A thousand of everything, written straight to the tables the reports read."""
    funder_id = database.query_one("SELECT id FROM funders LIMIT 1")["id"]
    now = "2026-03-02T09:00:00Z"
    database.execute("PRAGMA foreign_keys = OFF")
    try:
        database._connection.executemany(
            "INSERT INTO clients (id, reference, name, funder_id, address_line1, city, postcode, "
            "telephone, risk_flags, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    f"cli_{n}",
                    f"CLI-{n:05d}",
                    f"Client {n}",
                    funder_id,
                    f"{n} Bridge Street",
                    "Leeds",
                    "LS1 4AP",
                    None,
                    "",
                    "active",
                    now,
                    now,
                )
                for n in range(1, CLIENTS + 1)
            ],
        )
        database._connection.executemany(
            "INSERT INTO carers (id, reference, name, employment_type, "
            "contracted_minutes_per_week, pay_rate_cents, status, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    f"car_{n}",
                    f"CAR-{n:05d}",
                    f"Carer {n}",
                    "employed",
                    900,
                    1_500,
                    "active",
                    now,
                    now,
                )
                for n in range(1, CARERS + 1)
            ],
        )
        database._connection.executemany(
            "INSERT INTO invoices (id, number, funder_id, period_start, period_end, state, "
            "issued_on, due_on, minutes_billed, subtotal_cents, tax_cents, total_cents, "
            "credited_cents, retained_cents, created_at, updated_at) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (
                    f"inv_{n}",
                    f"INV-{n:06d}",
                    funder_id,
                    "2026-03-01",
                    "2026-03-31",
                    "issued",
                    "2026-04-01",
                    "2026-05-01",
                    60,
                    1_000,
                    0,
                    1_000,
                    0,
                    0,
                    now,
                    now,
                )
                for n in range(1, INVOICES + 1)
            ],
        )
    finally:
        database.execute("PRAGMA foreign_keys = ON")


def _counts(database) -> dict[str, int]:
    return {
        "clients": int(database.query_one("SELECT COUNT(*) AS n FROM clients")["n"]),
        "carers": int(database.query_one("SELECT COUNT(*) AS n FROM carers")["n"]),
        "invoices": int(database.query_one("SELECT COUNT(*) AS n FROM invoices")["n"]),
        "invoiced_cents": int(
            database.query_one("SELECT COALESCE(SUM(total_cents), 0) AS n FROM invoices")["n"]
        ),
    }


if __name__ == "__main__":
    sys.exit(main())
