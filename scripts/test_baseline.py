"""Record how many tests each test file holds, so a deleted guard cannot pass.

The suite is the only thing standing between a rule and a regression, and a
whole file replaced rather than extended loses its guards silently: the gates
stay green because nothing left is failing. This writes the count per file, and
``tests/test_suite_size.py`` refuses a tree that has lost a file or a test.

    python scripts/test_baseline.py --write     # after adding tests
    python scripts/test_baseline.py             # show the difference
"""

from __future__ import annotations

import argparse
import ast
import json
from pathlib import Path

BASELINE = Path("tests/baseline_tests.json")


def count_tests(path: Path) -> int:
    """The number of test functions a file defines."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    return sum(
        1
        for node in ast.walk(tree)
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
        and node.name.startswith("test_")
    )


def survey(root: Path = Path("tests")) -> dict[str, int]:
    return {
        str(path.name): count_tests(path)
        for path in sorted(root.glob("test_*.py"))
        if path.name != BASELINE.name
    }


def load(path: Path = BASELINE) -> dict[str, int]:
    files: dict[str, int] = json.loads(path.read_text(encoding="utf-8"))["files"]
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="record the counts now")
    args = parser.parse_args(argv)
    found = survey()
    if args.write:
        BASELINE.write_text(
            json.dumps({"files": found, "total": sum(found.values())}, indent=2) + "\n",
            encoding="utf-8",
        )
        print(f"recorded {sum(found.values())} tests in {len(found)} files")
        return 0
    recorded = load()
    for name, count in sorted(found.items()):
        was = recorded.get(name)
        if was is None:
            print(f"{name}: new, {count} tests")
        elif count < was:
            print(f"{name}: {was} -> {count} (lost {was - count})")
    print(f"total {sum(found.values())}, recorded {sum(recorded.values())}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
