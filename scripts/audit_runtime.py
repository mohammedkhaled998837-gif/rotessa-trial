"""Audit what a user actually installs, not what the build installs.

A dependency audit over the development set reports the toolchain: pytest, ruff,
mypy and their transitive packages. Those never reach a user's machine, and a CVE
in one of them that has no fixed release for a supported Python turns the audit
red for good, which is how a red build becomes background noise.

So this audits the runtime set only: what the package declares it needs, with the
extras stripped. An advisory against one of those is a real one, to be upgraded or
skipped with a written reason in `SECURITY.md`.

    python scripts/audit_runtime.py            # audit the runtime set
    python scripts/audit_runtime.py --list     # print the set and stop
"""

from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from importlib import metadata
from pathlib import Path

PACKAGE = "rotessa"
REQUIREMENT = re.compile(r"^(?P<name>[A-Za-z0-9._-]+)(?P<extras>\[[^\]]*\])?(?P<rest>.*)$")


def runtime_requirements(declared: list[str]) -> list[str]:
    """The requirements a user installs, without the extras and their markers.

    ``importlib.metadata`` hands back every requirement with its environment
    marker, including the ones that belong to an extra such as ``sentry``. Those
    are opt-in, so they are not part of what installing the package pulls in.
    """
    wanted: list[str] = []
    for line in declared:
        if "extra ==" in line:
            continue
        match = REQUIREMENT.match(line.split(";")[0].strip())
        if match is None:
            continue
        wanted.append(f"{match.group('name')}{match.group('rest')}".strip())
    return sorted(set(wanted))


def declared_by(package: str) -> list[str]:
    try:
        return list(metadata.requires(package) or [])
    except metadata.PackageNotFoundError:
        return []


def write_requirements(lines: list[str], path: Path) -> Path:
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return path


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--list", action="store_true", help="print the runtime set and stop")
    parser.add_argument(
        "--out",
        default=str(Path("build") / "runtime-requirements.txt"),
        help="where to write the runtime requirement file",
    )
    arguments = parser.parse_args(argv)
    requirements = runtime_requirements(declared_by(PACKAGE))
    if not requirements:
        print("this package declares no runtime requirements, so there is nothing to audit")
        return 0
    if arguments.list:
        print("\n".join(requirements))
        return 0
    out = Path(arguments.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    write_requirements(requirements, out)
    if importlib.util.find_spec("pip_audit") is None:
        print(
            "pip-audit is not installed here; the audit runs in CI, where it is",
            file=sys.stderr,
        )
        return 3
    finished = subprocess.run(
        [sys.executable, "-m", "pip_audit", "-r", str(out), "--strict"],
        check=False,
    )
    return finished.returncode


if __name__ == "__main__":
    raise SystemExit(main())
