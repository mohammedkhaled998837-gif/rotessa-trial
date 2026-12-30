# Contributing to Rotessa

## Setup

```bash
git clone <repository> rotessa && cd rotessa
python -m venv .venv && . .venv/bin/activate
pip install -e '.[dev]'
```

The package installs a single console script, `rotessa`. Point it at a
scratch database while developing:

```bash
export ROTESSA_DB=/tmp/rotessa-dev.db
export ROTESSA_ACTOR=dev
rotessa db init
```

## Gates

Every change must pass all of these before it lands. CI runs the same set, so a
green local run is a green pull request.

```bash
pytest                                    # full suite, exit code checked directly
pytest --cov --cov-fail-under=82          # coverage floor, raised as tests land
ruff check . && ruff format --check .     # lint and formatting
mypy                                      # strict, no untyped defs anywhere
pylint --errors-only src/rotessa          # cross-module errors ruff cannot see
ruff check --select S src                 # security rules, one documented skip
vulture                                   # dead code, configured in pyproject
codespell src tests docs README.md         # spelling, because docs are shipped
node tools/duplication.mjs . --max-exact 17 --max-blocks 15   # informational

python tools/fresh_install.py --prepare    # empty venv, every extra, once per commit
python tools/fresh_install.py --verify     # the suite in that venv, as the gate runs it
```


## Updating dependencies

`structlog` is the only runtime dependency, declared in `pyproject.toml` and
locked in `uv.lock`.

Every requirement, in the runtime set and in each extra, names a range with a
floor **and** a ceiling, and the ceiling is the next major above the locked
version. A floor alone is a promise about the day it was written: an install
months later resolves a major nobody tested, and the failure lands on the person
who installed rather than on the change that allowed it. `tests/test_dependencies.py`
reads `pyproject.toml` and refuses a requirement that names only a floor. When a
library changes its API between majors, the code learns both shapes rather than
assuming the one it was written against: `observability.report_error` opens the
error tracker's scope with whichever opener the installed SDK offers, because the
extra is optional and the version is whatever `pip` resolves.

- **Every pull request:** `pip-audit` runs over the runtime set in CI
  (`scripts/audit_runtime.py`), and the lockfile is checked with
  `uv sync --locked`. A red audit is fixed before merge, never waived.
- **Monthly:** the maintainer runs `uv lock --upgrade`, re-runs the suite and the
  gates, and lands the result as one `chore(deps):` commit with the changelog line
  saying what moved.
- **On an advisory:** if the advisory names a runtime package, upgrade it and
  release a patch the same day. If it names a development tool only, it is out of
  the audit's scope by design (see `SECURITY.md`) and is upgraded on the monthly
  pass rather than in a hurry.

## Releasing

There are two kinds of gate, and each one is declared in exactly one place:

* **Local gates** run on the release machine: the suite, the linter, the
  formatter, the type checker, the security rules, pylint's errors, the spelling
  check, the editor contract, the file-size ratchet, the fresh install and the
  coverage floor. They block the tag and the pull request both, and
  `scripts/release.py` and `.github/workflows/ci.yml` run the same commands with
  the same numbers. The fresh install is the one that needs the network, because
  it builds a virtual environment and installs the package into it: it is a gate
  here and a job in CI, never a step somebody remembers. It runs in two stages
  because a download and a suite do not fit one command window, and `--verify`
  refuses a record made for any commit but the one being tagged.
* **CI-only gates** need the network or docker: the runtime dependency audit
  (`pip-audit`, run by `scripts/audit_runtime.py` over the runtime set, which
  asks about what a user installs rather than the development toolchain), the
  container build and smoke test, and the health probe against the running
  container. They block a pull request and not a tag, because the release machine
  has neither a network nor a docker daemon. `continue-on-error` is never put on
  them to dodge a failure: a red one is a result to fix.

`continue-on-error` is allowed on exactly one thing: a gate that is red by a
recorded decision, such as the duplication measure, which is reported and not
blocking.

`make release VERSION=x.y.z` is the only way a tag is made. The five gates do not
fit inside one command window any more, so the script has two stages that can be
run separately: `python scripts/release.py --check X.Y.Z` runs every gate and
records the result (commit, version, gates, and a fingerprint of the file) inside
`.git`, and `python scripts/release.py --tag X.Y.Z` writes the tag only from a
result that still stands. A result that is missing, edited, for another version,
older than thirty minutes, or made on a different commit is refused. It refuses a dirty
tree, a package version or changelog that disagrees with the version asked for, a
tag that already exists, and any red gate (suite, lint, format, types, security
rules). `make release VERSION=x.y.z DRY=1` runs the same checks and stops before
the tag. A tag that was written over a red tree is not moved: the fix goes into
the commit after it and the incident is recorded in `CHANGELOG.md`.

### Duplication ceilings

`tools/duplication.mjs` measures exact duplicate logic lines across the whole
tree and repeated six-line blocks in the product sources. Test setup is excluded
from the block measure: the same three commands seeding the same three records
is readable repetition, not a piece of knowledge living in two places. The ceilings only ever ratchet **down**. If a change makes the
gate red, the change is what gets fixed, never the ceiling. The ceiling is 17% exact and 15 blocks. The measured values after the last
refactor are **16.9% exact and 14 blocks**. The remaining exact repetition is
mostly Python's own vocabulary: `raise InputError(` opens sixty times and `with
database.transaction():` twenty-six, which are the shape of the code rather
than a piece of knowledge living in two places. The last pass removed the
repeated `actor=actor,` at every audit call by making the actor a positional
parameter of `journal`, and the next pass should do the same for the store's
row mappers.

## How the code is arranged

| Layer | Lives in | Owns |
| --- | --- | --- |
| Declarations | `src/rotessa/specs/` | closed sets of states, the state machines |
| Persistence | `src/rotessa/store/` | SQL, row mapping, transactions, migrations |
| Domain | `src/rotessa/domain/` | the rules, the arithmetic, the audit entries |
| Presentation | `src/rotessa/cli/` | parsing, formatting, exit codes |

Rules that keep it honest:

- The domain layer never builds SQL; the store never decides a rule.
- Every mutation opens one transaction and writes its audit entry inside it.
- Money is integer cents, rounded once, in `money.py`.
- Errors are typed with a stable code; nothing raises a bare `Exception`.
- No function-local imports, no `getattr` probing, no duck typing.

## Tests

- Behaviour tests go through the real entry point: the CLI function, the exit
  code, and the JSON body.
- Seeding goes through the domain services wherever possible, so a test cannot
  create a state the product forbids.
- Property tests cover money splits and window arithmetic.
- Every new rule needs a test that fails when the rule is removed.

## Commits

Conventional prefixes (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`,
`chore:`). One self-contained change per commit, tests green at every commit.
Feature work goes on a branch and merges with `--no-ff`; milestones get a
semver tag.

## Documentation

Documented commands, flags and defaults are pinned by tests: if the parser and
the docs disagree, the suite fails. Add a docs example when you add a command.
