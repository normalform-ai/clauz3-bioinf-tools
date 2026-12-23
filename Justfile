# Clauz3 bioinformatics libraries.

sources := "cz3tools clauz3_bioinf tests"

default: test

# Everything: lint, type-check, runtime tests and doctests, proof cases.
test: check pytest cases

pytest:
    uv run pytest

# Smoke tests against the real services (network).
live:
    uv run pytest -m live tests

doctest:
    uv run pytest cz3tools clauz3_bioinf --doctest-modules

check:
    uv run ruff format --check {{sources}}
    uv run ruff check {{sources}}
    uv run mypy cz3tools clauz3_bioinf tests/test_*.py

# Prove every case: *_pass.py must prove, *_fail.py must not.
cases:
    cd tests && just test

fmt:
    uv run ruff format {{sources}}
    uv run ruff check --fix {{sources}}

# Every trusted effect as JSON, for the workflow and Lean generators.
manifest:
    uv run python -m clauz3_bioinf manifest

validate-manifests:
    for m in cz3tools/*/clauz3.yaml; do uv run python -m clauz3.libraries.manifest "$m"; done
