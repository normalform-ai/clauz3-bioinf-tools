# Clauz3 bioinformatics libraries.

default: test

# Everything: lint, type-check, runtime tests and doctests, proof cases.
test: check pytest cases

pytest:
    uv run pytest

# Smoke tests against the real services (network).
live:
    uv run pytest -m live tests

doctest:
    uv run pytest tools --doctest-modules

check:
    uv run ruff format --check tools tests
    uv run ruff check tools tests
    uv run mypy tools tests/test_*.py

# Prove every case: *_pass.py must prove, *_fail.py must not.
cases:
    cd tests && just test

fmt:
    uv run ruff format tools tests
    uv run ruff check --fix tools tests

validate-manifests:
    for m in tools/*/clauz3.yaml; do uv run python -m clauz3.libraries.manifest "$m"; done
