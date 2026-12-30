"""The formatting contract in .editorconfig is enforced, not aspirational.

ruff formats the Python. The Markdown, the workflows and the CSVs are the files
nothing else reads, so the checker is tested on what it must catch as well as on
the repository it must pass.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

CHECKER = Path(__file__).resolve().parent.parent / "tools" / "editorconfig_check.py"


def load_checker():
    spec = importlib.util.spec_from_file_location("editorconfig_check", CHECKER)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    # A dataclass with slots resolves its own module by name while it is built,
    # so the module has to be registered before it runs.
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def test_the_rules_are_read_from_the_config() -> None:
    checker = load_checker()

    rules = checker.read_rules(
        """
        root = true
        [*]
        insert_final_newline = true
        trim_trailing_whitespace = true
        [*.md]
        trim_trailing_whitespace = false
        """
    )

    assert [rule.pattern for rule in rules] == ["*", "*.md"]
    assert rules[1].trim_trailing_whitespace is False


def test_a_markdown_file_may_keep_its_trailing_spaces(tmp_path: Path) -> None:
    checker = load_checker()
    page = tmp_path / "notes.md"
    page.write_text("two spaces mean a line break  \nand this one is plain\n", encoding="utf-8")
    rules = checker.read_rules(checker.CONFIG.read_text(encoding="utf-8"))

    rule = checker.rule_for(rules, page, tmp_path)

    assert rule is not None
    assert checker.violations(page, rule) == []


def test_a_python_file_with_trailing_whitespace_is_a_violation(tmp_path: Path) -> None:
    checker = load_checker()
    module = tmp_path / "thing.py"
    module.write_text("x = 1 \n", encoding="utf-8")
    rules = checker.read_rules(checker.CONFIG.read_text(encoding="utf-8"))

    rule = checker.rule_for(rules, module, tmp_path)

    assert rule is not None
    assert checker.violations(module, rule) == [f"{module}:1: trailing whitespace"]


def test_a_missing_final_newline_is_a_violation(tmp_path: Path) -> None:
    checker = load_checker()
    module = tmp_path / "thing.py"
    module.write_text("x = 1", encoding="utf-8")
    rules = checker.read_rules(checker.CONFIG.read_text(encoding="utf-8"))

    rule = checker.rule_for(rules, module, tmp_path)

    assert rule is not None
    assert checker.violations(module, rule) == [f"{module}: missing a final newline"]


def test_the_repository_passes_its_own_contract() -> None:
    checker = load_checker()

    assert checker.main() == 0
