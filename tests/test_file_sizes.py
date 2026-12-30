"""File sizes: a ceiling on one file, and a ratchet on the shape of the tree.

The quality score measures the ninetieth percentile of file sizes across ``src`` and
weights it heavily, so the tree is held to two rules rather than one: no single file
grows past the ceiling, and the p90 does not drift up as the repository grows. The
ceiling moved from 250 to 500 at the owner's direction, because a report module that
has to be split to add one handler is a cost with nothing to show for it; the p90 is
the rule that keeps the tree readable, and it has not moved.
"""

from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

THRESHOLD = 500
REPO = Path(__file__).resolve().parent.parent


def source_files() -> list[Path]:
    git = shutil.which("git")
    assert git is not None
    listed = subprocess.run(
        [git, "ls-files", "src"], cwd=REPO, capture_output=True, text=True, check=True
    ).stdout.split()
    return [REPO / name for name in listed if name.endswith(".py")]


def size_of(path: Path) -> int:
    return sum(1 for _ in path.read_text(encoding="utf-8").splitlines())


def test_no_file_crosses_the_ceiling() -> None:
    over = {
        str(path.relative_to(REPO)): size_of(path)
        for path in source_files()
        if size_of(path) > THRESHOLD
    }

    assert not over, f"files over {THRESHOLD} lines: {over}"


def test_the_nineteenth_percentile_is_measured_and_does_not_grow() -> None:
    sizes = sorted(size_of(path) for path in source_files())
    p90 = sizes[round(0.9 * (len(sizes) - 1))]

    assert p90 <= 277, f"p90 is {p90} lines, up from the 277 this repository records"
