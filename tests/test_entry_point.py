"""The real entry point, not the function behind it.

Every other test here calls ``main(argv)``, which skips everything a shell does:
the module, the console script, the exit status, the streams. A defect in that
path is invisible to them, so each core route is walked once through
``python -m rotessa`` and compared with the installed script. Any difference
between the two is a defect.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import rotessa

REPO = Path(__file__).resolve().parent.parent


def run_module(database: Path, *args: str) -> subprocess.CompletedProcess[str]:
    """Run the tool the way a shell would, through the module entry point."""
    env = {
        **os.environ,
        "ROTESSA_DB": str(database),
        "ROTESSA_ACTOR": "coordinator",
        "PYTHONPATH": str(REPO / "src"),
    }
    return subprocess.run(
        [sys.executable, "-m", "rotessa", *args],
        cwd=REPO,
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )


def test_the_module_reports_its_version_as_json(tmp_path: Path) -> None:
    finished = run_module(tmp_path / "desk.db", "version", "--json")

    assert finished.returncode == 0, finished.stderr
    assert json.loads(finished.stdout)["version"] == rotessa.__version__


def test_the_module_prints_help_with_the_command_groups(tmp_path: Path) -> None:
    finished = run_module(tmp_path / "desk.db", "--help")

    assert finished.returncode == 0, finished.stderr
    assert "invoice" in finished.stdout
    assert "rota" in finished.stdout


def test_a_core_route_runs_through_the_module(tmp_path: Path) -> None:
    database = tmp_path / "desk.db"

    assert run_module(database, "db", "init").returncode == 0
    added = run_module(
        database,
        "funder",
        "add",
        "--name",
        "City Council",
        "--rate",
        "24.00",
        "--funded-minutes",
        "120",
        "--json",
    )
    assert added.returncode == 0, added.stderr
    listed = run_module(database, "invoice", "list", "--json")

    assert listed.returncode == 0, listed.stderr
    assert json.loads(listed.stdout) == []


def test_the_installed_script_returns_the_same_exit_status_as_the_module(
    tmp_path: Path,
) -> None:
    # The console script is installed by `pip install -e .`; when it is not, the
    # module route is the only one and the comparison has nothing to compare.
    script = shutil.which("rotessa")
    if script is None:
        return
    database = tmp_path / "desk.db"
    env = {**os.environ, "ROTESSA_DB": str(database), "ROTESSA_ACTOR": "coordinator"}

    installed = subprocess.run(
        [script, "invoice", "show", "INV-2026-99999"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    through_module = run_module(database, "invoice", "show", "INV-2026-99999")

    assert installed.returncode == through_module.returncode == 2


def test_the_container_healthcheck_command_succeeds_on_a_fresh_database(tmp_path: Path) -> None:
    """The probe in the Dockerfile is a command, so it is tested as one."""
    dockerfile = (REPO / "Dockerfile").read_text(encoding="utf-8")
    assert "HEALTHCHECK" in dockerfile
    assert '"rotessa", "diag", "health"' in dockerfile
    database = tmp_path / "desk.db"
    assert run_module(database, "db", "init").returncode == 0

    finished = run_module(database, "diag", "health")

    assert finished.returncode == 0, finished.stderr


def test_the_module_and_the_console_script_agree(tmp_path: Path) -> None:
    # The console script is installed by `pip install -e .`; when it is not, the
    # module route is the only one and the comparison has nothing to compare.
    script = shutil.which("rotessa")
    if script is None:
        return
    database = tmp_path / "desk.db"
    env = {**os.environ, "ROTESSA_DB": str(database), "ROTESSA_ACTOR": "coordinator"}

    installed = subprocess.run(
        [script, "version", "--json"],
        env=env,
        capture_output=True,
        text=True,
        check=False,
        timeout=60,
    )
    through_module = run_module(database, "version", "--json")

    assert installed.returncode == through_module.returncode == 0
    assert json.loads(installed.stdout) == json.loads(through_module.stdout)


def test_an_unknown_command_exits_with_a_usage_error(tmp_path: Path) -> None:
    finished = run_module(tmp_path / "desk.db", "invoices", "list")

    assert finished.returncode == 2
    assert "usage" in finished.stderr.lower()


def test_a_rule_violation_exits_non_zero_with_the_reason(tmp_path: Path) -> None:
    database = tmp_path / "desk.db"
    assert run_module(database, "db", "init").returncode == 0

    finished = run_module(database, "invoice", "show", "INV-2026-99999")

    # 2 is the exit status a shell reads as a failed command: an entry point that
    # swallowed the status would report success to CI and to the container probe.
    assert finished.returncode == 2
    assert "no invoice with that number" in finished.stderr
