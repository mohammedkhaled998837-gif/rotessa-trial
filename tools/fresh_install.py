#!/usr/bin/env python3
"""Prove the package installs and passes from an empty environment.

The development environment is not evidence about a clean one: it already holds
every dependency, at the version that was current when it was built. An optional
extra that nobody installs until a user does, or a library that changed its API
between the version tested and the version resolved today, fails only on the
machine that starts from nothing.

So this builds a virtual environment somewhere outside the tree, installs the
package with every extra, and runs the whole suite with the interpreter it
created. It is a release gate, not a habit: a tag is refused until it is green.

Two stages, because a download and a suite do not fit one command window:

* ``--prepare`` builds the environment for the commit that is checked out and
  records what it installed inside ``.git``;
* ``--verify`` runs the suite in that environment, and refuses a record made for
  a different commit, so a green result can never describe older code. The suite
  is run in two halves (``--shard 1/2``, ``--shard 2/2``) because a release runs
  every gate inside one command window and a whole suite does not fit in it.

With neither flag it does both, which is what a machine with time to spare does.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import venv
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

#: What a user gets when they ask for everything the package offers.
EXTRAS = ".[sentry,dev]"

#: Inside ``.git`` so that recording an install can never dirty the tree.
RECORD = Path(".git") / "fresh-install.json"


def head() -> str:
    """The commit the environment is being built for."""
    completed = subprocess.run(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, capture_output=True, text=True, check=True
    )
    return completed.stdout.strip()


def interpreter(environment: Path) -> Path:
    """The python inside a virtual environment, wherever the platform puts it."""
    if os.name == "nt":  # pragma: no cover - the release machine is not Windows
        return environment / "Scripts" / "python.exe"
    return environment / "bin" / "python"


def run(command: list[str], *, cwd: Path = ROOT) -> tuple[int, str]:
    """Run one command and return its status with the output that explains it."""
    completed = subprocess.run(command, cwd=cwd, capture_output=True, text=True, check=False)
    return completed.returncode, (completed.stdout + completed.stderr).strip()


def build(environment: Path) -> tuple[int, str]:
    """Create the environment and install the package with every extra into it."""
    venv.EnvBuilder(with_pip=True, clear=True).create(environment)
    python = str(interpreter(environment))
    for command in (
        [python, "-m", "pip", "install", "--quiet", "--upgrade", "pip"],
        [python, "-m", "pip", "install", "--quiet", "-e", EXTRAS],
    ):
        status, output = run(command)
        if status != 0:
            return status, output
    return run([python, "-m", "pip", "freeze"])


def compile_bytecode(environment: Path) -> None:
    """Compile what was just installed, so the first run does not pay for it.

    A fresh environment has no bytecode caches, and a first run that imports the package
    and the tools it ships compiles them on the way through. Preparing the environment is
    the moment that cost belongs to.
    """
    python = interpreter(environment)
    run([str(python), "-m", "compileall", "-q", str(environment / "lib")])
    run([str(python), "-m", "compileall", "-q", str(ROOT / "src")])


def prepare(environment: Path) -> int:
    """Build the environment and record the commit it belongs to."""
    status, output = build(environment)
    if status != 0:
        sys.stdout.write(f"fresh install failed while installing:\n{output}\n")
        return status
    compile_bytecode(environment)
    installed = [line for line in output.splitlines() if line.strip()]
    RECORD.write_text(
        json.dumps(
            {
                "head": head(),
                "environment": str(environment),
                "extras": EXTRAS,
                "packages": len(installed),
                "recorded_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            },
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    sys.stdout.write(f"fresh install prepared: {len(installed)} packages in {environment}\n")
    return 0


def recorded() -> dict[str, object]:
    """The install record, or an empty one when nothing has been prepared."""
    try:
        return json.loads(RECORD.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def test_files() -> list[Path]:
    """The test files, sorted, so a shard is the same slice on every machine."""
    return sorted(path for path in (ROOT / "tests").glob("test_*.py") if path.is_file())


def shard_files(shard: int, of: int) -> list[str]:
    """The test files in one shard, balanced by size rather than by name.

    Heaviest first, each into the shard carrying the least so far: a file's size
    is a poor measure of its running time, and a shard that gathers the big ones
    outgrows its window on its own.
    """
    files = sorted(test_files(), key=lambda item: (-weight(item), item.name))
    bins: list[list[Path]] = [[] for _ in range(of)]
    loads = [0] * of
    for path in files:
        lightest = loads.index(min(loads))
        bins[lightest].append(path)
        loads[lightest] += weight(path)
    return [str(path.relative_to(ROOT)) for path in sorted(bins[shard - 1])]


def weight(path: Path) -> int:
    """How much of a window one test file takes: its tests, and its size beside them.

    A file with five tests that each spawn the command line costs more than its
    test count says, so the bytes are counted too, at a quarter of their weight.
    """
    text = path.read_text(encoding="utf-8")
    return text.count("\ndef test_") + path.stat().st_size // 4096


def verify(shard: int | None = None, of: int | None = None) -> int:
    """Run the suite in the prepared environment, refusing a stale record."""
    record = recorded()
    environment = Path(str(record.get("environment", "")))
    if not record or not interpreter(environment).exists():
        sys.stdout.write(
            "no fresh install is recorded: run `python tools/fresh_install.py --prepare`\n"
        )
        return 2
    if record.get("head") != head():
        sys.stdout.write("the recorded fresh install was made for a different commit\n")
        return 2
    command = [str(interpreter(environment)), "-m", "pytest", "-q", "-p", "no:cacheprovider"]
    if shard is not None and of is not None:
        if not 1 <= shard <= of:
            sys.stdout.write(f"a shard is one of 1..{of}, not {shard}\n")
            return 2
        command.extend(shard_files(shard, of))
    status, output = run(command)
    sys.stdout.write(output + "\n")
    return status


def _shard(text: str | None) -> tuple[int | None, int | None]:
    """Parse ``N/M`` into the two numbers, or nothing when it was not given."""
    if text is None:
        return None, None
    parts = text.split("/")
    if len(parts) != 2 or not all(part.isdigit() for part in parts):
        raise SystemExit(f"--shard wants N/M, not {text!r}")
    return int(parts[0]), int(parts[1])


def main(argv: list[str] | None = None) -> int:
    """Prepare, verify, or do both."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else "")
    parser.add_argument("--prepare", action="store_true", help="build the environment only")
    parser.add_argument("--verify", action="store_true", help="run the suite in it")
    parser.add_argument(
        "--shard",
        metavar="N/M",
        default=None,
        help="run one slice of the suite, as 1/2 or 2/2",
    )
    parser.add_argument(
        "--environment",
        type=Path,
        default=None,
        help="where to build the virtual environment (default: a new temporary directory)",
    )
    arguments = parser.parse_args(argv)
    environment = arguments.environment or Path(tempfile.mkdtemp(prefix="rotessa-fresh-"))
    if arguments.prepare:
        return prepare(environment)
    shard, of = _shard(arguments.shard)
    if arguments.verify:
        return verify(shard, of)
    return prepare(environment) or verify(shard, of)


if __name__ == "__main__":
    sys.exit(main())
