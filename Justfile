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
    uv run pytest cz3tools --doctest-modules

check:
    uv run ruff format --check cz3tools tests
    uv run ruff check cz3tools tests
    uv run mypy cz3tools tests/test_*.py

# Prove every case: *_pass.py must prove, *_fail.py must not.
cases:
    cd tests && just test

fmt:
    uv run ruff format cz3tools tests
    uv run ruff check --fix cz3tools tests

validate-manifests:
    for m in cz3tools/*/clauz3.yaml; do uv run python -m clauz3.libraries.manifest "$m"; done
