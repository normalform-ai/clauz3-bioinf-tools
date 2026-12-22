"""The biocore operation classes agree with EDAM and name their own terms."""

from __future__ import annotations

import csv
import io
import sys
import urllib.request

import pytest

from cz3tools.biocore.trusted.events import EDAM, Operation


def operations(root: type[Operation] = Operation) -> list[type[Operation]]:
    """``root`` and every class below it."""
    return [root, *(c for sub in root.__subclasses__() for c in operations(sub))]


def test_each_operation_has_its_own_documented_iri() -> None:
    iris = [cls.edam for cls in operations()]
    assert len(set(iris)) == len(iris)
    for cls in operations():
        assert cls.edam in (cls.__doc__ or ""), cls.__name__


@pytest.mark.live
def test_operations_match_edam() -> None:
    """Every class carries EDAM's label, and its base is an EDAM ancestor."""
    url = "https://edamontology.org/EDAM.tsv"
    with urllib.request.urlopen(url, timeout=60) as response:  # noqa: S310
        text = response.read().decode()
    csv.field_size_limit(sys.maxsize)
    terms = {
        row["Class ID"]: row
        for row in csv.DictReader(io.StringIO(text), delimiter="\t")
    }

    def ancestors(iri: str) -> set[str]:
        parents = {p for p in terms[iri]["Parents"].split("|") if p.startswith(EDAM)}
        return parents.union(*(ancestors(p) for p in parents))

    for cls in operations():
        term = terms[cls.edam]
        assert term["Obsolete"] != "TRUE", cls.__name__
        assert term["Preferred Label"].replace(" ", "").lower() == cls.__name__.lower()
        if cls is not Operation:
            base = cls.__bases__[0]
            assert issubclass(base, Operation)
            assert base.edam in ancestors(cls.edam), cls.__name__
