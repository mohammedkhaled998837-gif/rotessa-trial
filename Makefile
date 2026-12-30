.PHONY: test lint release

test:
	python -m pytest -q

lint:
	ruff check .
	ruff format --check .
	mypy src/rotessa
	ruff check --select S src

# The only way a tag is made. `make release VERSION=0.46.0` runs every gate and
# tags; `make release VERSION=0.46.0 DRY=1` runs the checks and stops.
release:
	python scripts/release.py $(VERSION) $(if $(DRY),--dry-run,)
